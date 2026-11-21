"""Generated collections/fake history and goals; actual temporary reading only."""
from copy import deepcopy
from pathlib import Path
from threading import Event
from types import SimpleNamespace as NS
import json
import pytest
from PySide6.QtCore import Qt, Signal,QPoint
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog,QDialogButtonBox,QLabel,QMessageBox,QPushButton,QVBoxLayout
from shiboken6 import isValid
from qt_app import concept_group_dialog as ui
from test_concept_group_dialog import _ImmediateTask,_Store,_group,_member,_dataset
from test_learning_focused_help_ui import library,wait_for,capture
from test_learning_rule_intent_ui import reading


def make(scope,monkeypatch,*,empty=False,failed=False):
    import core.concept_groups as core
    monkeypatch.setattr(ui,'CoordinatedCallTask',_ImmediateTask)
    monkeypatch.setattr(core,'capture_members',lambda *a,**k:[_member(1)])
    from core.federated_dataset import LibraryImageIdentity
    dataset=_dataset();member=_member(1);identity=LibraryImageIdentity(member['library_id'],member['relative_path'])
    dataset.identity_for_path=lambda path:identity
    dataset.path_for_identity=lambda identity:Path('generated.png')
    store=_Store(() if empty else (_group(1,[_member(1)]),))
    if failed:store.fail_snapshot='Generated saved collection read failed'
    d=ui.ConceptGroupDialog(object(),store,dataset,selected_paths=[Path('generated.png')],dataset_current=lambda:True)
    scope.show(d,size=(1250,900));return d,store


def state(d,store):
    return (d.name.text(),d.description.toPlainText(),d._group_id,d._revision,
        deepcopy(store.payload),deepcopy(d._payload),d._details_dirty,d._rules_dirty,
        d.members_tabs.currentIndex(),d.rule_include_tags.text(),d.rule_include_words.text())


def settle(guide,lib):
    if lib._note_dirty():
        QTest.mouseClick(lib.save_note_button,Qt.LeftButton);wait_for(lambda:lib._task is None)
    assert not lib._note_dirty();lib.close();guide.close()


def test_exact_collection_guide_and_retained_cohort():
    from qt_app.help_content import SECTION_HELP
    from qt_app.learning_help_search import LEARNING_CONTEXT_TOPICS
    data=json.loads(Path('resources/learning/bundled_topics.json').read_bytes());topic=next(t for t in data['topics'] if t['topic_id']=='learning:training-collections')
    assert topic['body']==SECTION_HELP['training-collections'] and LEARNING_CONTEXT_TOPICS['training-collections']==topic['topic_id']
    for text in ['Create and Add','Ignored Images','Preview Matching Images','Save Rules','History & Versions','Record Current State','frozen','Save Note','does not itself','deliberately retry']:assert text in topic['body']


@pytest.mark.parametrize('theme',['dark','light'])
def test_visible_create_read_find_return_and_explicit_frozen_handoff(qt_test_scope,library,monkeypatch,theme):
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app,theme,False);d,store=make(qt_test_scope,monkeypatch,empty=True);group=theme+'-create'
    capture(d,group,'01_empty_collection');QTest.mouseClick(d.new_button,Qt.LeftButton)
    QTest.keyClicks(d.name,'Generated learning collection');QTest.keyClicks(d.description,'Generated collection detail draft')
    before=state(d,store);d.activateWindow();d.name.setFocus();QTest.keyClick(d,Qt.Key_F1);wait_for(lambda:d.help_button._help_dialog is not None)
    capture(d.help_button._help_dialog,group,'02_exact_collection_help');guide,lib=reading(d,library);reader=lib._reader
    assert lib._context=='training-collections'
    QTest.keyClick(reader.guide,Qt.Key_F,Qt.ControlModifier);QTest.keyClicks(reader.find_text,'Remove Selected Images');QTest.keyClick(reader.find_text,Qt.Key_Return)
    assert 'Match ' in reader.find_status.text();capture(reader,group,'03_find_membership_consequence')
    QTest.mouseClick(next(b for b in reader.findChildren(QPushButton) if b.accessibleName()=='Return to Learning Library'),Qt.LeftButton)
    lib.close();guide.close();assert state(d,store)==before and not any(c[0]=='create' for c in store.calls)
    QTest.mouseClick(d.save_button,Qt.LeftButton);assert [c[0] for c in store.calls].count('create')==1
    assert not d._current_group()['members'] and not any(c[0]=='add' for c in store.calls)
    capture(d,group,'04_saved_details_only');QTest.mouseClick(d.add_button,Qt.LeftButton)
    assert [c[0] for c in store.calls].count('add')==1 and len(d._current_group()['members'])==1
    calls=[];d.training_requested.connect(calls.append);QTest.mouseClick(d.prepare_button,Qt.LeftButton)
    assert len(calls)==1 and d.isVisible() and not d._closed
    assert calls[0]==d._current_group() and calls[0] is not d._current_group()
    d.training_requested.connect(lambda snapshot:d.complete_training_handoff());capture(d,group,'05_cancelled_goal_return')
    QTest.mouseClick(d.prepare_button,Qt.LeftButton);assert len(calls)==2 and d.result()==QDialog.Accepted and d._closed


@pytest.mark.parametrize('theme',['dark','light'])
def test_visible_membership_rules_and_history_keep_their_own_authority(qt_test_scope,library,monkeypatch,theme):
    import core.concept_groups as core
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app,theme,False);d,store=make(qt_test_scope,monkeypatch);group=theme+'-advanced'
    QTest.mouseClick(d.members.viewport(),Qt.LeftButton,pos=d.members.visualItemRect(d.members.item(0,0)).center());QTest.mouseClick(d.remove_button,Qt.LeftButton);assert not d._current_group()['members'] and len(d._current_group()['ignored_members'])==1
    # Navigate through the visible tab, never by injecting a stack index.
    bar=d.members_tabs.tabBar();QTest.mouseClick(bar,Qt.LeftButton,pos=bar.tabRect(2).center());QTest.mouseClick(d.ignored_members.viewport(),Qt.LeftButton,pos=d.ignored_members.visualItemRect(d.ignored_members.item(0,0)).center())
    capture(d,group,'01_ignored_membership');before=state(d,store);g,l=reading(d,library);l._reader.close();settle(g,l);assert state(d,store)==before
    QTest.mouseClick(d.restore_button,Qt.LeftButton);assert len(d._current_group()['members'])==1 and not d._current_group()['ignored_members']
    QTest.mouseClick(bar,Qt.LeftButton,pos=bar.tabRect(1).center())
    check=d.rule_library_checks['library.synthetic'];QTest.mouseClick(check,Qt.LeftButton,pos=QPoint(8,check.height()//2));QTest.keyClicks(d.rule_include_tags,'blue, ceramic')
    assert check.isChecked() and d.rule_include_tags.text()=='blue, ceramic'
    def prepared(collection,rules,dataset,**kwargs):
        return NS(group_id=collection['id'],preview=NS(rules=deepcopy(rules),paths=(Path('generated-auto.png'),)),members=(_member(2),))
    monkeypatch.setattr(core,'prepare_rule_update',prepared)
    scroll=d.rules_scroll.verticalScrollBar();scroll.setFocus();QTest.keyClick(scroll,Qt.Key_End)
    QTest.mouseClick(d.preview_rules_button,Qt.LeftButton);assert d._prepared_rules is not None and d.save_rules_button.isEnabled(),d.rule_status.text()
    item=d.rule_preview.item(0,2)
    assert d.rule_preview.fontMetrics().horizontalAdvance(item.text())<=d.rule_preview.columnWidth(2)
    assert item.toolTip()==item.text()
    before=state(d,store);g,l=reading(d,library);l._reader.close();settle(g,l);assert state(d,store)==before
    capture(d,group,'02_explicit_rule_preview');scroll.setFocus();QTest.keyClick(scroll,Qt.Key_End);QTest.mouseClick(d.save_rules_button,Qt.LeftButton)
    assert [c[0] for c in store.calls].count('apply_rules')==1 and d._current_group()['rules']['include_tags']==['blue','ceramic']
    QTest.mouseClick(d.disable_rules_button,Qt.LeftButton);assert d._current_group().get('rules') is None and len(d._current_group()['members'])==2
    class History(QDialog):
        busyChanged=Signal(bool)
        def __init__(self):
            super().__init__(d);self._task=None;self.setWindowTitle('Generated saved-history consumer');layout=QVBoxLayout(self);layout.addWidget(QLabel('Generated observation only. No restore executes.'))
            self.finish=QPushButton('Return to collection');self.finish.clicked.connect(self.reject);layout.addWidget(self.finish)
    histories=[]
    def open_history(group_id,callback,**kwargs):
        h=History();histories.append((h,kwargs));h.show();return h
    d.history_opener=open_history;d._update_actions();before=state(d,store)
    QTest.mouseClick(d.observe_history_button,Qt.LeftButton);assert histories[-1][1]=={'observation_only':True}
    QTest.mouseClick(histories[-1][0].finish,Qt.LeftButton);assert state(d,store)==before
    QTest.mouseClick(d.history_button,Qt.LeftButton);assert histories[-1][1]=={}
    QTest.mouseClick(histories[-1][0].finish,Qt.LeftButton);assert state(d,store)==before
    capture(d,group,'03_members_retained_after_rules_disabled')


@pytest.mark.parametrize('route',['build','accept','done','reject','close','escape','shutdown','accepted-handoff'])
def test_actual_note_refuses_result_or_handoff_without_replay(qt_test_scope,library,monkeypatch,route):
    monkeypatch.setattr(QMessageBox,'warning',lambda *a,**k:QMessageBox.Cancel)
    d,store=make(qt_test_scope,monkeypatch);calls=[];d.training_requested.connect(calls.append)
    g,l=reading(d,library);l._reader.close();l.note.setPlainText('Generated collection note');before=state(d,store);results=[];d.finished.connect(results.append)
    if route=='build':QTest.mouseClick(d.prepare_button,Qt.LeftButton)
    elif route=='done':d.done(QDialog.Accepted)
    elif route=='escape':QTest.keyClick(d,Qt.Key_Escape)
    elif route=='shutdown':assert d.request_background_shutdown()
    elif route=='accepted-handoff':assert not d.complete_training_handoff()
    else:getattr(d,route)()
    qt_test_scope.settle();assert d.isVisible() and not d._closed and not calls and not results and state(d,store)==before
    settle(g,l);qt_test_scope.settle();assert not calls and not results
    if route=='build':
        QTest.mouseClick(d.prepare_button,Qt.LeftButton);assert len(calls)==1
    else:d.reject();assert d._closed


@pytest.mark.parametrize('theme',['dark','light'])
def test_visible_note_refusal_save_and_deliberate_training_retry(qt_test_scope,library,monkeypatch,theme):
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app,theme,False);monkeypatch.setattr(QMessageBox,'warning',lambda *a,**k:QMessageBox.Cancel)
    d,store=make(qt_test_scope,monkeypatch);calls=[];d.training_requested.connect(calls.append);before=state(d,store)
    g,l=reading(d,library);l._reader.close();QTest.mouseClick(l.notes_button,Qt.LeftButton)
    assert l.note.isVisible();QTest.keyClicks(l.note,'Generated note: membership and training remain separate.')
    capture(l,theme+'-notes','01_unsaved_reading_note');QTest.mouseClick(d.prepare_button,Qt.LeftButton)
    assert not calls and not d._closed and l.isVisible() and state(d,store)==before
    settle(g,l);qt_test_scope.settle();assert not calls
    QTest.mouseClick(d.prepare_button,Qt.LeftButton);assert len(calls)==1 and d.isVisible() and state(d,store)==before
    capture(d,theme+'-notes','02_explicit_retry_return')


@pytest.mark.parametrize('theme',['dark','light'])
def test_failed_saved_load_explains_reload_without_empty_creation(qt_test_scope,library,monkeypatch,theme):
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app,theme,False);d,store=make(qt_test_scope,monkeypatch,failed=True);group=theme+'-reload'
    assert not d.new_button.isEnabled() and 'Generated saved collection read failed' in d.status.text()
    capture(d,group,'01_saved_load_unavailable');g,l=reading(d,library);l._reader.close();settle(g,l)
    store.fail_snapshot='';QTest.mouseClick(d.reload_button,Qt.LeftButton)
    assert d._snapshot_error=='' and d._current_group() is not None and d.prepare_button.isEnabled();capture(d,group,'02_saved_reload_complete')


@pytest.mark.parametrize('theme',['dark','light'])
def test_delayed_reading_search_refuses_handoff_and_returns_without_replay(qt_test_scope,library,monkeypatch,theme):
    from qt_app.theme import apply_theme
    from core.learning_help_catalog import help_guide_topics
    import qt_app.learning_help_search as helper
    apply_theme(qt_test_scope.app,theme,False);d,store=make(qt_test_scope,monkeypatch);calls=[];d.training_requested.connect(calls.append);g,l=reading(d,library);l._reader.close();l.close()
    entered,release=Event(),Event();topics=help_guide_topics([('generated:collections','Generated Collections','## Collections\n\nReview membership.','synthetic:G32A')])
    def held(*a,**k):entered.set();assert release.wait(10);assert not k['should_continue']();raise InterruptedError('Generated reading return')
    monkeypatch.setattr(helper,'bundled_help_topics',lambda:topics);monkeypatch.setattr(helper,'search_help_guides',held)
    QTest.mouseClick(next(b for b in g.findChildren(QPushButton) if b.accessibleName()=='Search all local Help guides'),Qt.LeftButton);search=g._learning_search_dialog
    try:
        QTest.keyClicks(search.query,'Collections');QTest.keyClick(search.query,Qt.Key_Return);wait_for(entered.is_set);QTest.qWait(1100)
        assert search.activity.active and 'Elapsed 1' in search.activity_scope.text();capture(search,theme+'-search','01_delayed_reading_activity')
        before=state(d,store);QTest.mouseClick(d.prepare_button,Qt.LeftButton);assert not calls and state(d,store)==before and not d._closed
        release.set();wait_for(lambda:not isValid(search) or not search.isVisible());assert not calls;capture(d,theme+'-search','02_no_queued_training_request')
        g.close();QTest.mouseClick(d.prepare_button,Qt.LeftButton);assert len(calls)==1
    finally:
        release.set()
        if isValid(search):wait_for(lambda:search._task is None)
