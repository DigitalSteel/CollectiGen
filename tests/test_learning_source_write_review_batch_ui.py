"""Synthetic source-write review intents;never execute backup/correction/restore."""
from pathlib import Path
from types import SimpleNamespace
from contextlib import contextmanager
import copy,json,os
import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog,QDialogButtonBox,QLabel,QLineEdit,QVBoxLayout,QPushButton,QMessageBox
from threading import Event
from shiboken6 import isValid
from test_learning_focused_help_ui import wait_for,capture,library

ROLES=('metadata-protection','metadata-plan','metadata-result','correction-protection','correction-plan','correction-result')

def make(scope,tmp_path,m,role,*,held=False,privacy=False,kind='training_txt'):
    from core.paths import USER_DATA_DIR
    from core import metadata_backup as mb,source_correction as sc
    from core.external_write_policy import ExternalWritePolicy
    from core.external_write_transaction import ExternalWriteDecision
    from qt_app import metadata_backup_dialog as md,source_correction_dialog as sd
    repo=Path(__file__).resolve().parents[1]
    assert tmp_path.resolve().is_relative_to(repo) and USER_DATA_DIR.resolve().is_relative_to(repo)
    assert USER_DATA_DIR.resolve()==Path(os.environ['TAG_MANAGER_PYTEST_USER_DATA_DIR']).resolve()
    calls=[]
    def forbidden(*a,**k):calls.append('forbidden');raise AssertionError('Actual backup/correction services forbidden')
    m.setattr(mb,'MetadataBackupService',forbidden);m.setattr(sc,'SourceCorrectionService',forbidden)
    m.setattr(ExternalWritePolicy,'backup_destination_issues',lambda *a,**k:('Synthetic unavailable destination',) if held else ())
    policy=ExternalWritePolicy('ask',str(tmp_path/'synthetic-backup'))
    image=tmp_path/'synthetic.png';source=tmp_path/'synthetic.txt';recovery=tmp_path/'synthetic-recovery.json'
    decision=ExternalWriteDecision.from_values(backup_enabled=False,privacy_confirmation_required=privacy,privacy_message='Synthetic boundary confirmation;no actual private data')
    choices=tuple(sc.SourceCorrectionChoice(key,label,'Synthetic reviewed choice','synthetic') for key,label in [(sc.SOURCE_ONLY,'Remove source only'),(sc.PROJECTION_EXCLUSION,'Keep fact,omit training'),(sc.PAIRED_IMAGE_KNOWLEDGE,'Correct fact and source')])
    mp=mb.MetadataBackupPlan([mb.MetadataBackupPlanItem(image,'change','Synthetic target')],backup_enabled=False,privacy_confirmation_required=privacy,privacy_message='Synthetic boundary confirmation',history_operations={})
    mr=mb.MetadataBackupResult([mb.MetadataBackupResultItem(image,'verified','Synthetic verified outcome')],recovery_manifest=recovery)
    sp=sc.SourceCorrectionPlan(image,source,kind,'tag','synthetic_tag','held' if held else 'change','Synthetic held outcome' if held else 'Synthetic exact preview',original_text='synthetic_tag, kept',updated_text='kept',occurrence_count=1,confirmed_in_image_knowledge=True,choices=choices,write_decision=decision)
    sr=sc.SourceCorrectionResult('failed' if held else 'complete','Synthetic result',source,recovery_manifest=None if held else recovery,source_kind=kind)
    inputs=(policy,mp,mr,sp,sr);before=copy.deepcopy(inputs)
    parent=QDialog();layout=QVBoxLayout(parent);draft=QLineEdit('Independent synthetic owner draft',parent);layout.addWidget(draft)
    constructors={'metadata-protection':lambda:md.MetadataBackupProtectionDialog(policy,None,parent),'metadata-plan':lambda:md.MetadataBackupPlanDialog(mp,parent,restore_available=True),'metadata-result':lambda:md.MetadataBackupResultDialog(mr,parent),'correction-protection':lambda:sd.SourceCorrectionProtectionDialog(policy,None,parent,source_kind=kind),'correction-plan':lambda:sd.SourceCorrectionPlanDialog(sp,parent),'correction-result':lambda:sd.SourceCorrectionResultDialog(sr,parent)}
    d=constructors[role]();results=[];d.finished.connect(results.append)
    if role.endswith('protection'):action=d.preview_button
    elif role.endswith('plan'):action=d.apply_button
    elif role=='correction-result':action=d.restore_button
    else:action=d.findChild(QDialogButtonBox).button(QDialogButtonBox.Close)
    return SimpleNamespace(d=d,parent=parent,draft=draft,inputs=inputs,before=before,calls=calls,results=results,action=action,role=role,scope=scope)

def finish(o):
    assert o.inputs==o.before and not o.calls and o.draft.text()=='Independent synthetic owner draft'
    if isValid(o.d):o.d.reject()
    o.parent.close()

@pytest.mark.parametrize('role',ROLES)
def test_six_source_review_constructors_are_synthetic(qt_test_scope,tmp_path,monkeypatch,role):
    o=make(qt_test_scope,tmp_path,monkeypatch,role)
    try:assert not o.d.isVisible() and not o.calls and o.action is not None
    finally:finish(o)

@contextmanager
def actor(scope,tmp_path,m,role,theme='dark',**kwargs):
    from qt_app.theme import apply_theme
    apply_theme(scope.app,theme,False);o=make(scope,tmp_path,m,role,**kwargs)
    o.d.setModal(True);scope.show(o.parent,size=(400,180));scope.show(o.d,size=(o.d.width(),o.d.height()))
    try:yield o
    finally:finish(o)

def state(o):
    d=o.d
    return (getattr(d,'action',None),getattr(d,'ask_backup',None).isChecked() if hasattr(d,'ask_backup') else None,d.privacy_confirmation.isChecked() if getattr(d,'privacy_confirmation',None) else None,d.isVisible(),QDialog.result(d),tuple(o.results),copy.deepcopy(o.inputs),o.draft.text())

class Reading(QDialog):
    def __init__(self,parent):
        super().__init__(parent);self.setProperty('collectigenLearningLibraryOwner',True);self.refuse=True;self.show()
    def closeEvent(self,event):
        if self.refuse:event.ignore()
        else:super().closeEvent(event)

@pytest.mark.parametrize('role',ROLES)
def test_six_owner_help_returns_and_holds_result(qt_test_scope,tmp_path,monkeypatch,role,theme='dark'):
    with actor(qt_test_scope,tmp_path,monkeypatch,role,theme) as o:
        d=o.d;group=theme+'-source-write-'+role;capture(d,group,'01_default')
        if hasattr(d,'ask_backup'):d.ask_backup.setChecked(False)
        capture(d,group,'02_choice');before=state(o)
        QTest.mouseClick(d.help_button,Qt.LeftButton);guide=d.help_button._help_dialog
        assert guide.windowTitle()==d.windowTitle()+' Help';guide.close();assert state(o)==before
        child=Reading(d);QTest.mouseClick(o.action,Qt.LeftButton);assert state(o)==before
        child.refuse=False;child.close();QTest.qWait(30);assert state(o)==before
        QTest.mouseClick(o.action,Qt.LeftButton);assert len(o.results)==1 and not o.calls
        expected={'metadata-protection':'continue','metadata-plan':'apply','correction-protection':'continue','correction-plan':'apply','correction-result':'restore'}
        if role in expected:assert d.action==expected[role] and o.results==[QDialog.Accepted]

@pytest.mark.parametrize('role,field,expected',[('metadata-protection','configure_button','configure'),('metadata-plan','restore_button','restore'),('correction-protection','configure_button','configure'),('correction-protection','projection_button','projection_exclusion'),('correction-plan','projection_button','projection_exclusion'),('correction-plan','paired_button','paired_image_knowledge')])
def test_alternative_intent_waits_before_assignment(qt_test_scope,tmp_path,monkeypatch,role,field,expected):
    from core.source_correction import PROJECTION_EXCLUSION,PAIRED_IMAGE_KNOWLEDGE
    expected={'projection_exclusion':PROJECTION_EXCLUSION,'paired_image_knowledge':PAIRED_IMAGE_KNOWLEDGE}.get(expected,expected)
    with actor(qt_test_scope,tmp_path,monkeypatch,role,held=role.endswith('protection')) as o:
        b=getattr(o.d,field);assert b.isVisible() and b.isEnabled();before=state(o);child=Reading(o.d)
        QTest.mouseClick(b,Qt.LeftButton);assert state(o)==before
        child.refuse=False;child.close();QTest.qWait(20);assert state(o)==before
        QTest.mouseClick(b,Qt.LeftButton);assert o.d.action==expected and o.results==[QDialog.Accepted] and not o.calls

@pytest.mark.parametrize('role',['metadata-plan','correction-plan'])
def test_privacy_gate_is_still_required(qt_test_scope,tmp_path,monkeypatch,role):
    with actor(qt_test_scope,tmp_path,monkeypatch,role,privacy=True) as o:
        assert not o.action.isEnabled();QTest.mouseClick(o.action,Qt.LeftButton);assert not o.results and o.d.action==''
        o.d.privacy_confirmation.setChecked(True);assert o.action.isEnabled()
        capture(o.d,'dark-source-write-branches',role+'-confirmation');QTest.mouseClick(o.action,Qt.LeftButton)
        assert o.results==[QDialog.Accepted] and not o.calls

def test_held_source_result_offers_no_restore(qt_test_scope,tmp_path,monkeypatch):
    with actor(qt_test_scope,tmp_path,monkeypatch,'correction-result','light',held=True,kind='managed_metadata') as o:
        assert not o.d.restore_button.isVisible() and not o.results
        capture(o.d,'light-source-write-branches','failed-result-no-restore')

def test_metadata_no_change_space_and_recovery_holds(qt_test_scope,tmp_path,monkeypatch):
    from core.metadata_backup import MetadataBackupPlan,MetadataBackupPlanItem
    from qt_app.metadata_backup_dialog import MetadataBackupPlanDialog
    change=[MetadataBackupPlanItem(tmp_path/'synthetic.png','change','Synthetic target')]
    for name,plan,kwargs in [('no-change',MetadataBackupPlan(backup_enabled=False),{}),('no-space',MetadataBackupPlan(change,available_free_bytes=0,required_free_bytes=100),{}),('recovery-hold',MetadataBackupPlan(change,backup_enabled=False),{'recovery_required':True})]:
        d=MetadataBackupPlanDialog(plan,**kwargs)
        try:
            assert not d.apply_button.isEnabled()
            qt_test_scope.show(d,size=(d.width(),d.height()));capture(d,'dark-source-write-branches',name)
        finally:d.close()

def test_held_metadata_correction_keeps_apply_unavailable(qt_test_scope,tmp_path,monkeypatch):
    with actor(qt_test_scope,tmp_path,monkeypatch,'correction-plan','light',held=True,kind='managed_metadata') as o:
        assert not o.action.isEnabled() and o.d.before.toPlainText()=='synthetic_tag, kept'
        capture(o.d,'light-source-write-branches','held-metadata-plan')
        QTest.mouseClick(o.action,Qt.LeftButton);assert not o.results and o.d.action==''

@pytest.mark.parametrize('role',['metadata-protection','correction-protection'])
def test_missing_protection_exposes_settings_without_preview(qt_test_scope,tmp_path,monkeypatch,role):
    with actor(qt_test_scope,tmp_path,monkeypatch,role,'light',held=True) as o:
        assert not o.action.isEnabled() and o.d.configure_button.isVisible()
        if role=='correction-protection':assert o.d.projection_button.isVisible()
        capture(o.d,'light-source-write-branches',role+'-missing-destination')

def test_partial_metadata_result_keeps_completed_and_failed_separate(qt_test_scope,tmp_path,monkeypatch):
    from core.metadata_backup import MetadataBackupResult,MetadataBackupResultItem
    from qt_app.metadata_backup_dialog import MetadataBackupResultDialog
    from PySide6.QtWidgets import QTreeWidget
    result=MetadataBackupResult([MetadataBackupResultItem(tmp_path/(x+'.png'),x,'Synthetic '+x) for x in ['verified','failed','not_processed']],cancelled=True)
    before=copy.deepcopy(result);d=MetadataBackupResultDialog(result)
    try:
        qt_test_scope.show(d,size=(d.width(),d.height()));text='\n'.join(x.text() for x in d.findChildren(QLabel))
        assert all(x in text for x in ['Cancelled safely','Changed and verified 1','Failed 1','Not processed 1'])
        assert d.findChild(QTreeWidget).topLevelItemCount()==3 and result==before
        capture(d,'dark-source-write-branches','partial-metadata-result')
    finally:d.close()

def test_shared_source_write_guide_and_current_cohort():
    from qt_app.help_content import SECTION_HELP
    from qt_app.learning_help_search import LEARNING_CONTEXT_TOPICS
    d=json.loads(Path('resources/learning/bundled_topics.json').read_bytes())
    topic=next(t for t in d['topics'] if t['topic_id']=='learning:source-write-review')
    assert topic['body']==SECTION_HELP['source-write-review']==json.loads(Path('docs/LEARNING_REVIEW_GUIDES_EDITORIAL.json').read_bytes())['topics']['learning:source-write-review']['body']
    assert LEARNING_CONTEXT_TOPICS['source-write-review']==topic['topic_id']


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
def test_shared_source_write_guide_returns_exact_plan(qt_test_scope,tmp_path,monkeypatch,library,theme):
    with actor(qt_test_scope,tmp_path,monkeypatch,'correction-plan',theme) as o:
        d=o.d;before=state(o);group=theme+'-source-write-guide'
        d.activateWindow();o.action.setFocus();wait_for(o.action.hasFocus);QTest.keyClick(o.action,Qt.Key_F1)
        wait_for(lambda:d.help_button._help_dialog is not None);guide=d.help_button._help_dialog
        assert guide.windowTitle()=='Review Training TXT Correction Help'
        scroll(guide.guide,guide,group,'01_help');guide.close();guide,lib=open_library(d,library)
        assert lib._context=='source-write-review';r=lib._reader;scroll(r.guide,r,group,'02_reader')
        QTest.keyClick(r.guide,Qt.Key_F,Qt.ControlModifier);QTest.keyClicks(r.find_text,'Before/After preview')
        QTest.keyClick(r.find_text,Qt.Key_Return);assert r.guide.textCursor().hasSelection()
        r.close();lib.close();guide.close();assert state(o)==before


def test_correction_representative_failed_note_requires_explicit_retry(qt_test_scope,tmp_path,monkeypatch,library):
    with actor(qt_test_scope,tmp_path,monkeypatch,'correction-plan','dark') as o:
        d=o.d;guide,lib=open_library(d,library);lib._reader.close()
        QTest.mouseClick(lib.notes_button,Qt.LeftButton);lib.note.setFocus();QTest.keyClicks(lib.note,'Synthetic independent source review note')
        save=library[0].save_note
        def fail(*a,**k):raise OSError('Synthetic source review note unavailable')
        monkeypatch.setattr(library[0],'save_note',fail);monkeypatch.setattr(QMessageBox,'warning',lambda *a,**k:QMessageBox.Cancel)
        QTest.mouseClick(lib.save_note_button,Qt.LeftButton);wait_for(lambda:lib._task is None);before=state(o)
        QTest.mouseClick(o.action,Qt.LeftButton);assert state(o)==before
        capture(lib,'dark-source-write-note','01_failed_note_holds_result')
        monkeypatch.setattr(library[0],'save_note',save);QTest.mouseClick(lib.save_note_button,Qt.LeftButton)
        wait_for(lambda:lib._task is None and not lib._note_dirty())
        assert library[0].note('learning:source-write-review')=='Synthetic independent source review note'
        lib.close();guide.close();QTest.qWait(30);assert state(o)==before
        capture(d,'dark-source-write-note','02_explicit_retry_ready');QTest.mouseClick(o.action,Qt.LeftButton)
        assert o.results==[QDialog.Accepted] and not o.calls


def test_correction_representative_delayed_search_cancels_without_replay(qt_test_scope,tmp_path,monkeypatch):
    from qt_app import learning_help_search as helper
    from core.learning_help_catalog import help_guide_topics
    with actor(qt_test_scope,tmp_path,monkeypatch,'correction-plan','light') as o:
        d=o.d;topics=help_guide_topics([('generated:review','Synthetic review','## Review\n\nRead first.','synthetic:G60A')])
        monkeypatch.setattr(helper,'bundled_help_topics',lambda:topics);entered,release=Event(),Event()
        def held(*a,**k):entered.set();assert release.wait(10);assert not k['should_continue']();raise InterruptedError('Synthetic search cancelled')
        monkeypatch.setattr(helper,'search_help_guides',held);QTest.mouseClick(d.help_button,Qt.LeftButton);guide=d.help_button._help_dialog
        QTest.mouseClick(next(b for b in guide.findChildren(QPushButton) if b.accessibleName()=='Search all local Help guides'),Qt.LeftButton);search=guide._learning_search_dialog
        try:
            QTest.keyClicks(search.query,'review');QTest.keyClick(search.query,Qt.Key_Return);wait_for(entered.is_set);QTest.qWait(1100)
            assert search.activity.active and 'Elapsed 1' in search.activity_scope.text()
            capture(search,'light-source-write-search','01_waiting_search');before=state(o)
            QTest.mouseClick(o.action,Qt.LeftButton);assert state(o)==before
            release.set();wait_for(lambda:not isValid(search) or not search.isVisible());guide.close();QTest.qWait(30);assert state(o)==before
            capture(d,'light-source-write-search','02_explicit_retry_ready');QTest.mouseClick(o.action,Qt.LeftButton)
            assert o.results==[QDialog.Accepted] and not o.calls
        finally:release.set()
