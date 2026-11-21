"""Synthetic authority/meaning/compatibility review;no actual migration or rules."""
from pathlib import Path
from types import SimpleNamespace
import copy,os
import pytest

ROLES=('authority','semantic','compatibility')
CLASSES={'authority':'ReusableValueAuthorityDecisionDialog','semantic':'ReusableValueSemanticReviewDialog',
         'compatibility':'ReusableValueMigrationPreviewDialog'}


def make(scope,tmp_path,monkeypatch,role,*,held=False,unused=False):
    from core.paths import USER_DATA_DIR
    from core import reusable_value_authority as data
    from qt_app import reusable_value_migration_dialog as module
    repo=Path(__file__).resolve().parents[1]
    assert tmp_path.resolve().is_relative_to(repo)
    assert USER_DATA_DIR.resolve()==Path(os.environ['TAG_MANAGER_PYTEST_USER_DATA_DIR']).resolve()
    assert USER_DATA_DIR.resolve().is_relative_to(repo)
    calls=[]
    def forbidden(*a,**k):calls.append('forbidden');raise AssertionError('Actual audit/migration services forbidden')
    for name in ['ReusableValueAuthorityAuditService','ReusableValueBindingMigrationService']:
        monkeypatch.setattr(data,name,forbidden)
    value=data.ReusableValueResolution('synthetic_blue','stable_tag',('synthetic:blue',),('Synthetic blue',),identity_basis='reviewed_stable_identity')
    if held:value=data.ReusableValueResolution('synthetic_unknown','unresolved')
    family=data.ReusableValueFamilyAudit('synthetic_color','user','synthetic-family','stable_tag_review',(value,),('Synthetic rule',))
    if unused:
        from dataclasses import replace
        family=replace(family,consumers=())
    case=data.ReusableValueParityCase('Synthetic rule','synthetic_blue',('synthetic_blue',),('synthetic_blue',),('synthetic_blue',))
    preview=data.ReusableValueMigrationPreview(family,(('synthetic_blue','synthetic:blue','Synthetic blue','reviewed_stable_identity'),),(case,),(),'synthetic-preview-fingerprint')
    if held:preview=data.ReusableValueMigrationPreview(family,(),(case,),('Synthetic held identity',),'synthetic-held-fingerprint')
    inputs=(family,preview);before=copy.deepcopy(inputs)
    from PySide6.QtWidgets import QDialog,QVBoxLayout,QLineEdit
    parent=QDialog();layout=QVBoxLayout(parent);draft=QLineEdit('Independent synthetic owner draft',parent);layout.addWidget(draft)
    d=getattr(module,CLASSES[role])(family if role=='authority' else preview,parent=parent)
    action=d.confirm_button if role=='semantic' else d.apply_button
    results=[];d.finished.connect(results.append)
    return SimpleNamespace(d=d,parent=parent,draft=draft,inputs=inputs,before=before,calls=calls,results=results,
        action=action,role=role,scope=scope)


def finish(o):
    from shiboken6 import isValid
    assert not o.calls and o.inputs==o.before and o.draft.text()=='Independent synthetic owner draft'
    if isValid(o.d):o.d.reject()
    o.parent.close()


@pytest.mark.parametrize('role',ROLES)
def test_three_legacy_review_constructors_use_only_synthetic_data(qt_test_scope,tmp_path,monkeypatch,role):
    o=make(qt_test_scope,tmp_path,monkeypatch,role)
    try:
        assert not o.d.isVisible() and not o.calls and o.inputs==o.before
        assert o.d.value_tree.topLevelItemCount()==1
        assert o.action is not None and o.action.isEnabled()==(role=='compatibility')
        if role=='authority':assert o.d.decision_box.count()==1
    finally:finish(o)


import json
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog
from test_learning_focused_help_ui import wait_for,capture


def state(o):
    d=o.d
    checks=tuple(d.value_tree.topLevelItem(i).checkState(0) for i in range(d.value_tree.topLevelItemCount()))
    fields=(d.decision(),d.rationale(),d.review_assertion.isChecked()) if o.role=='authority' else ()
    return checks,fields,o.action.isEnabled() if o.action else None,d.isVisible(),d.result(),tuple(o.results),tuple(o.calls),copy.deepcopy(o.inputs),o.draft.text()


def edit(o):
    d=o.d
    if o.role in {'authority','semantic'}:
        assert not o.action.isEnabled()
        for i in range(d.value_tree.topLevelItemCount()):d.value_tree.topLevelItem(i).setCheckState(0,Qt.Checked)
    if o.role=='authority':
        d.rationale_edit.setPlainText('Synthetic reviewed distinct lexical purpose')
        assert not o.action.isEnabled();d.review_assertion.setChecked(True)
        assert d.decision()=='retain_distinct'
    assert o.action and o.action.isEnabled()


class Reading(QDialog):
    def __init__(self,parent):
        super().__init__(parent);self.setProperty('collectigenLearningLibraryOwner',True);self.refuse=True;self.show()
    def closeEvent(self,event):
        if self.refuse:event.ignore()
        else:super().closeEvent(event)


@pytest.mark.parametrize('role',ROLES)
def test_three_owner_choices_survive_help_and_result_refusal(qt_test_scope,tmp_path,monkeypatch,role,theme='dark'):
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app,theme,False);o=make(qt_test_scope,tmp_path,monkeypatch,role)
    try:
        d=o.d;d.setModal(True);qt_test_scope.show(o.parent,size=(400,180));qt_test_scope.show(d,size=(d.width(),d.height()))
        group=theme+'-legacy-review-'+role;capture(d,group,'01_default');edit(o);capture(d,group,'02_edited');before=state(o)
        QTest.mouseClick(d.help_button,Qt.LeftButton);guide=d.help_button._help_dialog
        assert guide is not None and guide.windowTitle()==d.windowTitle()+' Help'
        guide.close();assert state(o)==before
        child=Reading(d);QTest.mouseClick(o.action,Qt.LeftButton);assert state(o)==before
        child.refuse=False;child.close();QTest.qWait(30);assert state(o)==before
        QTest.mouseClick(o.action,Qt.LeftButton);assert o.results==[QDialog.Accepted] and not o.calls
    finally:finish(o)


@pytest.mark.parametrize('role',['semantic','compatibility'])
def test_held_identity_never_grants_migration_authority(qt_test_scope,tmp_path,monkeypatch,role):
    o=make(qt_test_scope,tmp_path,monkeypatch,role,held=True)
    try:
        if role=='semantic':
            assert o.d.value_tree.topLevelItem(0).isDisabled() and not o.action.isEnabled()
            o.action.click();assert not o.results
        else:assert o.action is None and o.inputs[1].held_reasons and not o.inputs[1].ready_for_later_review
        assert not o.calls and o.inputs==o.before
    finally:finish(o)


def test_one_legacy_review_article_and_current_cohort():
    from qt_app.help_content import SECTION_HELP
    from qt_app.learning_help_search import LEARNING_CONTEXT_TOPICS
    d=json.loads(Path('resources/learning/bundled_topics.json').read_bytes())
    ids={a['topic_id'] for a in d['topics']}
    for a in d['topics']:
        for link in a.get('links',[]):assert not link.startswith('learning:') or link in ids
    a=next(x for x in d['topics'] if x['topic_id']=='learning:automation-value-review')
    assert a['body']==SECTION_HELP['automation-value-review']==json.loads(Path('docs/LEARNING_REVIEW_GUIDES_EDITORIAL.json').read_bytes())['topics']['learning:automation-value-review']['body']
    assert LEARNING_CONTEXT_TOPICS['automation-value-review']==a['topic_id']


from contextlib import contextmanager
from threading import Event
from PySide6.QtWidgets import QPushButton,QMessageBox
from shiboken6 import isValid
from test_learning_focused_help_ui import library


@contextmanager
def actor(scope,tmp_path,monkeypatch,role,theme,**kwargs):
    from qt_app.theme import apply_theme
    apply_theme(scope.app,theme,False);o=make(scope,tmp_path,monkeypatch,role,**kwargs)
    o.d.setModal(True);scope.show(o.parent,size=(400,180));scope.show(o.d,size=(o.d.width(),o.d.height()))
    try:yield o
    finally:finish(o)


def scroll(browser,host,group,prefix):
    QTest.keyClick(browser,Qt.Key_Home,Qt.ControlModifier);bar=browser.verticalScrollBar();n=0
    while True:
        capture(host,group,f'{prefix}_{n:02d}');n+=1
        if bar.value()==bar.maximum():break
        bar.setValue(min(bar.maximum(),bar.value()+max(1,bar.pageStep()-24)));QTest.qWait(15)


def open_library(d,library):
    QTest.mouseClick(d.help_button,Qt.LeftButton);guide=d.help_button._help_dialog
    QTest.mouseClick(next(b for b in guide.findChildren(QPushButton) if b.accessibleName()=='Open offline Learning Library'),Qt.LeftButton)
    wait_for(lambda:library[1] and library[1][-1]._task is None and library[1][-1]._reader is not None)
    return guide,library[1][-1]


@pytest.mark.parametrize('theme',['dark','light'])
def test_shared_legacy_guide_returns_exact_preview(qt_test_scope,tmp_path,monkeypatch,library,theme):
    with actor(qt_test_scope,tmp_path,monkeypatch,'compatibility',theme) as o:
        d=o.d;before=state(o);group=theme+'-legacy-review-guide'
        d.activateWindow();o.action.setFocus();wait_for(o.action.hasFocus);QTest.keyClick(o.action,Qt.Key_F1)
        wait_for(lambda:d.help_button._help_dialog is not None);guide=d.help_button._help_dialog
        assert guide.windowTitle()=='Review Legacy Compatibility Help'
        scroll(guide.guide,guide,group,'01_help');guide.close();guide,lib=open_library(d,library)
        assert lib._context=='automation-value-review';r=lib._reader;scroll(r.guide,r,group,'02_reader')
        QTest.keyClick(r.guide,Qt.Key_F,Qt.ControlModifier);QTest.keyClicks(r.find_text,'companion identity metadata')
        QTest.keyClick(r.find_text,Qt.Key_Return);assert r.guide.textCursor().hasSelection()
        r.close();lib.close();guide.close();assert state(o)==before


def test_unused_authority_review_returns_choice_without_retiring(qt_test_scope,tmp_path,monkeypatch):
    with actor(qt_test_scope,tmp_path,monkeypatch,'authority','light',unused=True) as o:
        assert o.d.decision_box.count()==2;edit(o)
        o.d.decision_box.setFocus();QTest.keyClick(o.d.decision_box,Qt.Key_End)
        assert o.d.decision()=='retire_unused' and not o.inputs[0].consumers
        capture(o.d,'light-legacy-review-branch','unused_choice')
        QTest.mouseClick(o.action,Qt.LeftButton);assert o.results==[QDialog.Accepted] and not o.calls


def test_compatibility_representative_failed_note_requires_explicit_retry(qt_test_scope,tmp_path,monkeypatch,library):
    with actor(qt_test_scope,tmp_path,monkeypatch,'compatibility','dark') as o:
        d=o.d;edit(o);guide,lib=open_library(d,library);lib._reader.close()
        QTest.mouseClick(lib.notes_button,Qt.LeftButton);lib.note.setFocus();QTest.keyClicks(lib.note,'Synthetic independent legacy review note')
        save=library[0].save_note
        def fail(*a,**k):raise OSError('Synthetic legacy review note unavailable')
        monkeypatch.setattr(library[0],'save_note',fail);monkeypatch.setattr(QMessageBox,'warning',lambda *a,**k:QMessageBox.Cancel)
        QTest.mouseClick(lib.save_note_button,Qt.LeftButton);wait_for(lambda:lib._task is None);before=state(o)
        QTest.mouseClick(o.action,Qt.LeftButton);assert state(o)==before
        capture(lib,'dark-legacy-review-note','01_failed_note_holds_result')
        monkeypatch.setattr(library[0],'save_note',save);QTest.mouseClick(lib.save_note_button,Qt.LeftButton)
        wait_for(lambda:lib._task is None and not lib._note_dirty())
        assert library[0].note('learning:automation-value-review')=='Synthetic independent legacy review note'
        lib.close();guide.close();QTest.qWait(30);assert state(o)==before
        capture(d,'dark-legacy-review-note','02_explicit_retry_ready');QTest.mouseClick(o.action,Qt.LeftButton)
        assert o.results==[QDialog.Accepted] and not o.calls


def test_compatibility_representative_delayed_search_cancels_without_replay(qt_test_scope,tmp_path,monkeypatch):
    from qt_app import learning_help_search as helper
    from core.learning_help_catalog import help_guide_topics
    with actor(qt_test_scope,tmp_path,monkeypatch,'compatibility','light') as o:
        d=o.d;edit(o);topics=help_guide_topics([('generated:review','Synthetic review','## Review\n\nRead first.','synthetic:G59A')])
        monkeypatch.setattr(helper,'bundled_help_topics',lambda:topics);entered,release=Event(),Event()
        def held(*a,**k):entered.set();assert release.wait(10);assert not k['should_continue']();raise InterruptedError('Synthetic search cancelled')
        monkeypatch.setattr(helper,'search_help_guides',held);QTest.mouseClick(d.help_button,Qt.LeftButton);guide=d.help_button._help_dialog
        QTest.mouseClick(next(b for b in guide.findChildren(QPushButton) if b.accessibleName()=='Search all local Help guides'),Qt.LeftButton);search=guide._learning_search_dialog
        try:
            QTest.keyClicks(search.query,'review');QTest.keyClick(search.query,Qt.Key_Return);wait_for(entered.is_set);QTest.qWait(1100)
            assert search.activity.active and 'Elapsed 1' in search.activity_scope.text()
            capture(search,'light-legacy-review-search','01_waiting_search');before=state(o)
            QTest.mouseClick(o.action,Qt.LeftButton);assert state(o)==before
            release.set();wait_for(lambda:not isValid(search) or not search.isVisible());guide.close();QTest.qWait(30);assert state(o)==before
            capture(d,'light-legacy-review-search','02_explicit_retry_ready');QTest.mouseClick(o.action,Qt.LeftButton)
            assert o.results==[QDialog.Accepted] and not o.calls
        finally:release.set()
