"""Real workbench controls with synthetic rows;no actual relationship operation."""
from types import SimpleNamespace as NS
import pytest
from PySide6.QtCore import Qt,QItemSelectionModel,QEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QWidget,QDialog,QLineEdit,QPushButton,QComboBox
from qt_app.relationship_workbench import _TagBatchTab,_ReusableDetailsTab,_AuditTab,_TagListEntry,IncrementalResultRow
from test_learning_relationship_workbench_custody_ui import workbench,read,save
from test_learning_evaluation_completion_ui import Reading
from test_learning_focused_help_ui import capture
from test_learning_guided_review_completion_ui import guided_source_font


def base(o,n=420):
    o.d.tag_entries=tuple(_TagListEntry(str(i),f'Synthetic Tag {i:03}','Synthetic category',f'tag-{i:03}') for i in range(n))
    t=_TagBatchTab(o.d,title='Synthetic batch controls',description='Synthetic source;no catalog or transaction.',parent=o.d)
    o.d.tabs.insertTab(0,t,'Synthetic batch controls');o.d.tabs.setCurrentIndex(0)
    return t


def reusable(o):
    o.d.tag_entries=();o.d.categories.categories={}
    o.d.categories.reusable_modifier_family_ids=lambda:('family-a','family-b')
    o.d.categories.modifier_family_source=lambda _:''
    o.d.foundation.modifier_group_definitions=lambda *a:{'family-a':(NS(id='a',display='Synthetic A'),),'family-b':(NS(id='b',display='Synthetic B'),)}
    o.d.foundation.modifier_group_label=lambda family,*a:family
    t=_ReusableDetailsTab(o.d);o.d.tabs.insertTab(0,t,'Synthetic reusable controls');o.d.tabs.setCurrentIndex(0)
    t.family.setCurrentIndex(0)
    return t

@pytest.mark.parametrize('gesture',['typing','scope','selection','paging','focus'])
def test_native_and_direct_gestures_refuse_reading_without_replay(workbench,gesture):
    o=workbench;t=base(o);r=read(o)
    if gesture=='typing':QTest.keyClicks(t.search,'abc')
    elif gesture=='scope':QTest.keyClick(t.scope,Qt.Key_Down)
    elif gesture=='selection':QTest.mouseClick(t.view.viewport(),Qt.LeftButton,pos=t.view.visualRect(t.model.index(0,0)).center())
    elif gesture=='paging':t.more.click()
    else:t.focus_tag('1')
    assert t.search.text()=='' and t.scope.currentData()=='selected' and not t.selected_ids() and t.model.rowCount()==200
    r.refuse=False;r.close();assert t.model.rowCount()==200 and not t.selected_ids() and not o.cfg.calls
    if gesture=='typing':QTest.keyClicks(t.search,'abc');QTest.keyClick(t.search,Qt.Key_Return);assert t.model.rowCount()==0
    elif gesture=='scope':QTest.keyClick(t.scope,Qt.Key_Down);assert t.scope.currentData()=='filtered'
    elif gesture=='selection':t.focus_tag('1');assert t.selected_ids()==('1',)
    elif gesture=='paging':t.more.click();assert t.model.rowCount()==400
    else:t.focus_tag('1');assert t.selected_ids()==('1',)


def test_debounced_filter_abandons_on_reading_and_requires_explicit_enter(workbench):
    o=workbench;t=base(o);t.scope.setCurrentIndex(1);t.search.setText('tag-001');r=read(o)
    QTest.qWait(160)
    assert t.model.rowCount()==200 and o.d._workbench_pending(t) and not t.search_timer.isActive()
    built=[];o.d.plan_preview(t,lambda:built.append(t.target_ids()) or o.plan);assert not built
    r.refuse=False;r.close();QTest.qWait(150);assert not built and t.model.rowCount()==200
    o.cfg.on_consent=lambda dialog:QDialog.Rejected
    QTest.keyClick(t.search,Qt.Key_Return)
    assert t.model.rowCount()==1 and not o.d._workbench_pending(t)
    o.d.plan_preview(t,lambda:built.append(t.target_ids()) or o.plan)
    assert built==[('1',)] and len(o.cfg.dialogs)==1 and not o.cfg.calls


def test_active_debounce_cannot_supply_old_all_filtered_scope(workbench):
    o=workbench;t=base(o);t.scope.setCurrentIndex(1);t.search.setText('tag-001');built=[]
    o.d.plan_preview(t,lambda:built.append(t.target_ids()) or o.plan)
    assert not built and t.search_timer.isActive() and t.model.rowCount()==200
    QTest.keyClick(t.search,Qt.Key_Return);assert t.model.rowCount()==1 and not t.search_timer.isActive()

@pytest.mark.parametrize('change',['family','action','add','remove'])
def test_reusable_choices_and_tokens_settle_before_intent(workbench,change):
    o=workbench;t=reusable(o);t.choices.set_values(('tag:a',));r=read(o)
    if change=='family':t.family.setCurrentIndex(1)
    elif change=='action':t.action.setCurrentIndex(2)
    elif change=='add':
        t.choices.set_values(());t.choices.input.setCurrentIndex(0);t.choices.add_button.click()
    else:t.choices._remove('tag:a')
    expected=() if change=='add' else ('tag:a',)
    assert t.choices.values()==expected and not o.cfg.calls
    if change=='action':assert not t.family.isHidden()
    r.refuse=False;r.close();assert t.choices.values()==expected
    if change=='family':
        t.family.activated.emit(1);assert not t.choices.values() and 'tag:b' in t.choices.choice_values()
    elif change=='action':t.action.activated.emit(2);assert t.family.isHidden()
    elif change=='add':t.choices.add_button.click();assert t.choices.values()==('tag:a',)
    else:t.choices._remove('tag:a');assert t.choices.values()==()


def test_family_activation_after_change_does_not_repeat_reset(workbench):
    o=workbench;t=reusable(o);t.family.setCurrentIndex(1);t.choices.set_values(('tag:b',))
    t.family.activated.emit(1)
    assert t.choices.values()==('tag:b',) and not o.d._workbench_pending(t)


def test_audit_filter_and_paging_are_guarded_but_set_rows_is_owned_projection(workbench):
    o=workbench;t=_AuditTab(o.d,title='Synthetic audit',description='No catalog');o.d.tabs.insertTab(0,t,'Synthetic audit');o.d.tabs.setCurrentIndex(0)
    rows=tuple(IncrementalResultRow(str(i),(f'Synthetic {i}','Type','Active')) for i in range(420));t.set_rows(rows)
    r=read(o);t.search.setText('Synthetic 419');t.more.click()
    assert t.model.rowCount()==200 and o.d._workbench_pending(t)
    r.refuse=False;r.close();QTest.keyClick(t.search,Qt.Key_Return)
    assert t.model.rowCount()==1 and t.model.stable_id(t.model.index(0,0))=='419'


def test_owned_saved_refresh_updates_real_model_without_allowing_reentrant_filter(workbench):
    o=workbench;t=base(o,2);called=[]
    original=t._refresh_summaries_after_reading
    def refresh():called.append(True);return original()
    t._refresh_summaries_after_reading=refresh
    o.cfg.on_refresh=lambda fake:t.refresh_summaries()
    row=save(o)
    assert row['presented'] and called==[True,True] and o.d.last_result is o.result and not o.d._workbench_apply_hold
    assert o.d._workbench_refresh_context is None and not o.d._workbench_refresh_readers


def test_filter_during_busy_writer_is_not_replayed_by_saved_refresh(workbench):
    o=workbench;t=base(o,2)
    def apply():t.search.setText('not a match');t._filter();return o.result
    o.cfg.on_apply=apply;o.cfg.on_refresh=lambda fake:t.refresh_summaries();row=save(o)
    assert row['raw_return'] is o.result and row['presentation_error'] and o.d._workbench_pending(t)
    assert t.model.rowCount()==2 and o.d.changed and o.d.last_result is o.result


def test_independent_sibling_reader_and_note_are_untouched_by_filter_and_close(workbench):
    o=workbench;t=base(o,2);r=Reading(o.parent,'collectigenLearningLibraryOwner');note=QLineEdit('Independent sibling Note',r)
    try:
        t.search.setText('tag-001');QTest.keyClick(t.search,Qt.Key_Return);o.d.reject()
        assert o.finished==[0] and r.isVisible() and note.text()=='Independent sibling Note' and r.refuse
        assert not o.cfg.calls
    finally:r.refuse=False;r.close()


def test_parent_reader_stays_alive_when_its_child_workbench_returns(workbench):
    o=workbench;r=Reading(o.parent,'collectigenLearningLibraryOwner');note=QLineEdit('Independent parent Note',r)
    d=o.module.RelationshipWorkspaceDialog(o.parent.tags,o.parent.categories,o.parent.characters,r)
    try:
        o.scope.show(d,size=(1180,760));d.reject()
        assert d._workbench_closed and r.isVisible() and r.refuse and note.text()=='Independent parent Note'
    finally:QDialog.done(d,QDialog.Rejected);r.refuse=False;r.close()


def test_detached_view_cannot_publish_into_original_workbench(workbench):
    o=workbench;t=base(o,2);o.d.tabs.removeTab(0);t.setParent(None)
    try:t.search.setText('not a match');t._filter();assert t.model.rowCount()==2 and not o.cfg.calls
    finally:t.search_timer.stop();t.close();t.deleteLater()


def test_clean_reader_consumes_original_key_then_fresh_key_restores_prior_status(workbench):
    o=workbench;t=base(o,2);prior=o.d.status.text();r=read(o);r.refuse=False
    QTest.keyClicks(t.search,'x')
    assert not r.isVisible() and t.search.text()=='' and 'again' in o.d.status.text()
    QTest.keyClicks(t.search,'x')
    assert t.search.text()=='x' and o.d.status.text()==prior
    t.search_timer.stop()


def test_reader_lifetime_invalidates_old_filter_ticket_even_after_it_closes(workbench):
    o=workbench;t=base(o,2);t.search.setText('not a match');r=read(o);r.refuse=False;r.close()
    QTest.qWait(160)
    assert t.model.rowCount()==2 and o.d._workbench_pending(t)
    QTest.keyClick(t.search,Qt.Key_Return);assert t.model.rowCount()==0 and not o.d._workbench_pending(t)


def test_note_close_callback_cannot_schedule_a_filter_replay(workbench,monkeypatch):
    o=workbench;t=base(o,2);r=read(o);r.refuse=False
    import qt_app.learning_help_search as h
    original=h.close_learning_libraries
    def close(owner):
        t.search.setText('not a match');return original(owner)
    with monkeypatch.context() as patch:
        patch.setattr(h,'close_learning_libraries',close);QTest.keyClick(t.scope,Qt.Key_Down)
    QTest.qWait(160)
    assert t.scope.currentData()=='selected' and t.model.rowCount()==2 and not t.search_timer.isActive()
    assert o.d._workbench_pending(t)
    QTest.keyClick(t.search,Qt.Key_Return);assert t.model.rowCount()==0


def test_nested_reader_input_remains_usable_while_parent_writer_is_busy(workbench):
    o=workbench
    def apply():
        r=read(o);field=QLineEdit(r);field.show();QTest.keyClicks(field,'Independent Note')
        assert field.text()=='Independent Note'
        return o.result
    o.cfg.on_apply=apply;row=save(o)
    assert row['raw_return'] is o.result and row['presentation_held'] and o.d.changed


def test_native_tab_and_wheel_gestures_are_guarded(workbench):
    from PySide6.QtCore import QPoint,QPointF
    from PySide6.QtGui import QWheelEvent
    from PySide6.QtWidgets import QApplication
    o=workbench;t=base(o,2);r=read(o);bar=o.d.tabs.tabBar()
    QTest.mouseClick(bar,Qt.LeftButton,pos=bar.tabRect(1).center());assert o.d.tabs.currentIndex()==0
    event=QWheelEvent(QPointF(10,10),QPointF(t.scope.mapToGlobal(QPoint(10,10))),QPoint(),QPoint(0,-120),Qt.NoButton,Qt.NoModifier,Qt.NoScrollPhase,False)
    QApplication.sendEvent(t.scope,event);assert t.scope.currentData()=='selected' and r.isVisible()
    r.refuse=False;r.close();QTest.mouseClick(bar,Qt.LeftButton,pos=bar.tabRect(1).center())
    assert o.d.tabs.currentIndex()==1 and not o.cfg.calls

@pytest.mark.parametrize('known',[True,False])
def test_view_notice_cannot_erase_later_known_or_unknown_write_diagnostic(workbench,known):
    o=workbench;t=base(o,2)
    def apply():
        t.search.setText('not a match')
        if known:return o.result
        raise RuntimeError('Synthetic unknown result')
    o.cfg.on_apply=apply;o.cfg.on_refresh=lambda fake:t.refresh_summaries()
    o.d.preview(o.plan);before=o.d.status.text();assert o.d._workbench_view_return_status is None
    QTest.keyClick(t.search,Qt.Key_Return)
    assert t.model.rowCount()==0 and o.d.status.text()==before and o.d.changed is known

@pytest.mark.parametrize('theme',['light','dark'])
def test_visible_held_filter_and_explicit_current_scope(workbench,guided_source_font,theme):
    from qt_app.theme import apply_theme
    o=workbench;apply_theme(o.scope.app,theme);t=base(o);t.scope.setCurrentIndex(1)
    t.search.setText('tag-001');r=read(o);QTest.qWait(160)
    o.scope.settle();capture(o.d,theme+'-workbench-gestures','01_filter_held')
    assert o.d._workbench_pending(t) and t.model.rowCount()==200
    r.refuse=False;r.close();QTest.keyClick(t.search,Qt.Key_Return);o.scope.settle()
    capture(o.d,theme+'-workbench-gestures','02_filter_current')
    assert t.target_ids()==('1',) and 'Finish the filter' not in o.d.status.text() and not o.cfg.calls


def test_filter_retry_message_cannot_hide_original_source_hold(workbench):
    o=workbench;t=base(o,2);o.parent.state=NS();t.search.setText('not a match');t._filter()
    assert t.model.rowCount()==2 and o.d._workbench_write_hold and o.d._workbench_pending(t)
    assert 'original relationship source changed' in o.d.status.text()
    assert 'Finish the filter' not in o.d.status.text() and not o.cfg.calls
