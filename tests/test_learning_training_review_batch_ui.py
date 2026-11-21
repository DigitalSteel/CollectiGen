"""Five synthetic training reviews; no source/store/settings/restore execution."""
from pathlib import Path
from types import SimpleNamespace
from dataclasses import replace
import copy,os
import pytest

ROLES=('override','permission','preset','restore','draft')
CLASSES={'override':'TrainingCandidateOverrideDialog','permission':'TrainingPermissionDispositionDialog',
         'preset':'TrainingPresetPreviewDialog','restore':'TrainingRecommendationRestoreDialog',
         'draft':'TrainingPlanDraftPickerDialog'}


def make(scope,tmp_path,monkeypatch,role,*,variant=None):
    from core.paths import USER_DATA_DIR
    from core.training_candidate_selection import TrainingCandidate,TrainingCandidatePlan,TrainingGoal,TrainingCandidateSelectionService
    from core.export_profile import ExportProfile
    from core.training_configuration import recommended_training_configuration
    from core.training_presets import preview_training_preset
    from qt_app import training_candidate_plan_dialog as module
    import core.training_plan_drafts as drafts_module
    repo=Path(__file__).resolve().parents[1]
    assert tmp_path.resolve().is_relative_to(repo)
    assert USER_DATA_DIR.resolve()==Path(os.environ['TAG_MANAGER_PYTEST_USER_DATA_DIR']).resolve()
    assert USER_DATA_DIR.resolve().is_relative_to(repo)
    calls=[]
    def forbidden(*a,**k):calls.append('forbidden');raise AssertionError('Actual source/store/plan/controller execution forbidden')
    monkeypatch.setattr(TrainingCandidateSelectionService,'plan',forbidden)
    monkeypatch.setattr(drafts_module,'TrainingPlanDraftStore',forbidden)
    monkeypatch.setattr(drafts_module,'TrainingPlanDraft',forbidden)
    for name in ['TrainingCandidatePlanDialog','TrainingConfigurationDialog','TrainingCandidateGoalDialog']:
        monkeypatch.setattr(module,name,forbidden)
    candidate=TrainingCandidate(Path('synthetic-candidate.png'),'synthetic-candidate',{},None,
        'include','training','Synthetic existing recommendation')
    plan=TrainingCandidatePlan(TrainingGoal('Synthetic training goal'),'Synthetic scope','synthetic-scope',
        ExportProfile(name='Synthetic profile'),(candidate,))
    saved=recommended_training_configuration(target_model_family='SDXL',target_model_version='1.0')
    current=replace(saved,batch_size=4,override_reason='Synthetic expert draft')
    if variant=='preset_unchanged':current=saved
    if variant=='preset_incompatible':current=replace(current,target_resolution=512)
    preview=preview_training_preset(current,preset_id='lower_memory',training_image_count=1)
    # Explicit public field descriptors;never the unrelated dirty draft class/properties/store.
    drafts=tuple(SimpleNamespace(draft_id='synthetic-draft-'+str(i),name='Synthetic draft '+str(i),
        candidate_count=i,goal=SimpleNamespace(text='Synthetic goal '+str(i)),
        profile=SimpleNamespace(name='Synthetic profile',version=1),updated_at='2026-10-30') for i in (1,2))
    if variant=='draft_empty':drafts=()
    data={'candidate':candidate,'plan':plan,'saved':saved,'current':current,'preview':preview,'drafts':drafts}
    before=copy.deepcopy(data)
    cls=getattr(module,CLASSES[role])
    args={'override':(candidate,),'permission':(plan,),'preset':(preview,),'restore':(current,saved),'draft':(drafts,)}[role]
    from PySide6.QtWidgets import QDialog,QVBoxLayout,QLineEdit
    parent=QDialog();layout=QVBoxLayout(parent);draft=QLineEdit('Independent owner draft',parent);layout.addWidget(draft)
    d=cls(*args,parent=parent);results=[];d.finished.connect(results.append)
    action=getattr(d,{'override':'save_button','permission':'save_button','preset':'apply_button','restore':'restore_button','draft':'open_button'}[role])
    return SimpleNamespace(d=d,parent=parent,draft=draft,data=data,before=before,calls=calls,results=results,
        action=action,role=role,scope=scope)


def finish(o):
    from shiboken6 import isValid
    assert not o.calls and o.data==o.before and o.draft.text()=='Independent owner draft'
    if isValid(o.d):o.d.reject()
    o.parent.close()


@pytest.mark.parametrize('role',ROLES)
def test_five_training_review_constructors_use_only_synthetic_data(qt_test_scope,tmp_path,monkeypatch,role):
    o=make(qt_test_scope,tmp_path,monkeypatch,role)
    try:
        assert not o.d.isVisible() and not o.calls and o.data==o.before
        assert o.action.isEnabled()==(role not in {'override','permission'})
        if role=='permission':assert o.data['plan'].permission_unknown_count==5
        if role=='draft':assert o.d.selected_draft() is o.data['drafts'][0]
    finally:finish(o)


from contextlib import contextmanager
from threading import Event
import json
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog,QPushButton,QMessageBox
from shiboken6 import isValid
from test_learning_focused_help_ui import library,wait_for,capture


@contextmanager
def actor(scope,tmp_path,monkeypatch,role,theme,**kwargs):
    from qt_app.theme import apply_theme
    apply_theme(scope.app,theme,False);o=make(scope,tmp_path,monkeypatch,role,**kwargs)
    o.d.setModal(True);scope.show(o.parent,size=(400,180));scope.show(o.d,size=(o.d.width(),o.d.height()))
    try:yield o
    finally:finish(o)


def state(o):
    d=o.d
    if o.role=='override':fields=(d.decision.currentData(),d.role.currentData(),d.reason.toPlainText())
    elif o.role=='permission':fields=(d.status.currentData(),d.reason.toPlainText(),d.unknown_acknowledgement.isChecked())
    elif o.role=='preset':fields=(d.changes.currentIndex().row(),d.details.toPlainText(),d.apply_button.text())
    elif o.role=='restore':fields=(d.changes.currentIndex().row(),d.provenance.toPlainText(),d.change_detail.toPlainText())
    else:fields=(d.choice.currentData(),d.detail.text())
    return fields,o.action.isEnabled(),d.isVisible(),d.result(),tuple(o.results),tuple(o.calls),copy.deepcopy(o.data),o.draft.text()


def edit(o):
    d=o.d
    if o.role=='override':
        assert not o.action.isEnabled();d.decision.setFocus();QTest.keyClick(d.decision,Qt.Key_End)
        d.role.setFocus();QTest.keyClick(d.role,Qt.Key_End);d.reason.setPlainText('Synthetic reviewed override')
        assert d.override().decision=='exclude' and d.override().role=='holdout'
    elif o.role=='permission':
        assert not o.action.isEnabled();d.reason.setPlainText('Synthetic exact-scope evidence review')
        d.status.setFocus();QTest.keyClick(d.status,Qt.Key_End);assert not o.action.isEnabled()
        d.unknown_acknowledgement.setFocus();QTest.keyClick(d.unknown_acknowledgement,Qt.Key_Space)
        assert d.disposition().status=='proceed' and d.disposition().unknown_evidence_acknowledged
    elif o.role in {'preset','restore'}:
        d.changes.setFocus();QTest.keyClick(d.changes,Qt.Key_End)
    else:
        d.choice.setFocus();QTest.keyClick(d.choice,Qt.Key_End)
        assert d.selected_draft() is o.data['drafts'][1]
    assert o.action.isEnabled()


class Reading(QDialog):
    """One owner-wiring check;the complete stock marker matrix is retained G57A evidence."""
    def __init__(self,parent):
        super().__init__(parent);self.setProperty('collectigenLearningLibraryOwner',True);self.refuse=True;self.show()
    def closeEvent(self,event):
        if self.refuse:event.ignore()
        else:super().closeEvent(event)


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


@pytest.mark.parametrize('role',ROLES)
@pytest.mark.parametrize('theme',['dark','light'])
def test_five_owner_choices_survive_help_and_hold_completion(qt_test_scope,tmp_path,monkeypatch,library,role,theme):
    with actor(qt_test_scope,tmp_path,monkeypatch,role,theme) as o:
        d=o.d;group=theme+'-training-review-'+role;capture(d,group,'01_default')
        edit(o);capture(d,group,'02_edited');before=state(o)
        d.activateWindow();o.action.setFocus();wait_for(o.action.hasFocus);QTest.keyClick(o.action,Qt.Key_F1)
        wait_for(lambda:d.help_button._help_dialog is not None);guide=d.help_button._help_dialog
        assert guide.windowTitle()==d.windowTitle()+' Help'
        if role=='permission':
            # One shared guide/reader review per theme,not a repeat for each owner.
            shared=theme+'-training-review-guide';scroll(guide.guide,guide,shared,'01_help');guide.close()
            guide,lib=open_library(d,library);assert lib._context=='training-plan-review'
            r=lib._reader;scroll(r.guide,r,shared,'02_reader')
            QTest.keyClick(r.guide,Qt.Key_F,Qt.ControlModifier);QTest.keyClicks(r.find_text,'unknown source evidence')
            QTest.keyClick(r.find_text,Qt.Key_Return);assert r.guide.textCursor().hasSelection()
            r.close();lib.close()
        guide.close();assert state(o)==before
        child=Reading(d);QTest.mouseClick(o.action,Qt.LeftButton);assert state(o)==before
        child.refuse=False;child.close();QTest.qWait(30);assert state(o)==before
        QTest.mouseClick(o.action,Qt.LeftButton);assert o.results==[QDialog.Accepted] and not o.calls


def test_one_training_review_article_and_current_cohort():
    from qt_app.help_content import SECTION_HELP
    from qt_app.learning_help_search import LEARNING_CONTEXT_TOPICS
    d=json.loads(Path('resources/learning/bundled_topics.json').read_bytes())
    ids={a['topic_id'] for a in d['topics']}
    for a in d['topics']:
        for link in a.get('links',[]):assert not link.startswith('learning:') or link in ids
    a=next(x for x in d['topics'] if x['topic_id']=='learning:training-plan-review')
    assert a['body']==SECTION_HELP['training-plan-review']==json.loads(Path('docs/LEARNING_REVIEW_GUIDES_EDITORIAL.json').read_bytes())['topics']['learning:training-plan-review']['body']
    assert LEARNING_CONTEXT_TOPICS['training-plan-review']==a['topic_id']


@pytest.mark.parametrize('variant',['preset_unchanged','preset_incompatible'])
def test_preset_no_change_and_incompatible_branches(qt_test_scope,tmp_path,monkeypatch,variant):
    theme='light' if variant=='preset_unchanged' else 'dark'
    with actor(qt_test_scope,tmp_path,monkeypatch,'preset',theme,variant=variant) as o:
        if variant=='preset_unchanged':
            assert not o.data['preview'].changes and o.action.isEnabled() and o.action.text()=='Keep Current Settings'
        else:
            assert o.data['preview'].native_status=='native_incompatible' and not o.action.isEnabled()
            before=state(o);QTest.mouseClick(o.action,Qt.LeftButton);assert state(o)==before
        capture(o.d,theme+'-training-review-branch',variant)


def test_empty_draft_picker_has_no_open_authority(qt_test_scope,tmp_path,monkeypatch):
    with actor(qt_test_scope,tmp_path,monkeypatch,'draft','dark',variant='draft_empty') as o:
        assert not o.action.isEnabled() and o.d.selected_draft() is None and 'No saved draft' in o.d.detail.text()
        before=state(o);QTest.mouseClick(o.action,Qt.LeftButton);assert state(o)==before
        capture(o.d,'dark-training-review-branch','draft_empty')


def test_permission_representative_failed_note_requires_explicit_retry(qt_test_scope,tmp_path,monkeypatch,library):
    with actor(qt_test_scope,tmp_path,monkeypatch,'permission','dark') as o:
        d=o.d;edit(o);guide,lib=open_library(d,library);lib._reader.close()
        QTest.mouseClick(lib.notes_button,Qt.LeftButton);lib.note.setFocus();QTest.keyClicks(lib.note,'Synthetic independent training review note')
        save=library[0].save_note
        def fail(*a,**k):raise OSError('Synthetic training note unavailable')
        monkeypatch.setattr(library[0],'save_note',fail);monkeypatch.setattr(QMessageBox,'warning',lambda *a,**k:QMessageBox.Cancel)
        QTest.mouseClick(lib.save_note_button,Qt.LeftButton);wait_for(lambda:lib._task is None);before=state(o)
        QTest.mouseClick(o.action,Qt.LeftButton);assert state(o)==before
        capture(lib,'dark-training-review-note','01_failed_note_holds_result')
        monkeypatch.setattr(library[0],'save_note',save);QTest.mouseClick(lib.save_note_button,Qt.LeftButton)
        wait_for(lambda:lib._task is None and not lib._note_dirty())
        assert library[0].note('learning:training-plan-review')=='Synthetic independent training review note'
        lib.close();guide.close();QTest.qWait(30);assert state(o)==before
        capture(d,'dark-training-review-note','02_explicit_retry_ready');QTest.mouseClick(o.action,Qt.LeftButton)
        assert o.results==[QDialog.Accepted] and not o.calls


def test_permission_representative_delayed_search_cancels_without_replay(qt_test_scope,tmp_path,monkeypatch):
    from qt_app import learning_help_search as helper
    from core.learning_help_catalog import help_guide_topics
    with actor(qt_test_scope,tmp_path,monkeypatch,'permission','light') as o:
        d=o.d;edit(o);topics=help_guide_topics([('generated:review','Synthetic review','## Review\n\nRead first.','synthetic:G58A')])
        monkeypatch.setattr(helper,'bundled_help_topics',lambda:topics);entered,release=Event(),Event()
        def held(*a,**k):entered.set();assert release.wait(10);assert not k['should_continue']();raise InterruptedError('Synthetic search cancelled')
        monkeypatch.setattr(helper,'search_help_guides',held);QTest.mouseClick(d.help_button,Qt.LeftButton);guide=d.help_button._help_dialog
        QTest.mouseClick(next(b for b in guide.findChildren(QPushButton) if b.accessibleName()=='Search all local Help guides'),Qt.LeftButton);search=guide._learning_search_dialog
        try:
            QTest.keyClicks(search.query,'review');QTest.keyClick(search.query,Qt.Key_Return);wait_for(entered.is_set);QTest.qWait(1100)
            assert search.activity.active and 'Elapsed 1' in search.activity_scope.text()
            capture(search,'light-training-review-search','01_waiting_search');before=state(o)
            QTest.mouseClick(o.action,Qt.LeftButton);assert state(o)==before
            release.set();wait_for(lambda:not isValid(search) or not search.isVisible());guide.close();QTest.qWait(30);assert state(o)==before
            capture(d,'light-training-review-search','02_explicit_retry_ready');QTest.mouseClick(o.action,Qt.LeftButton)
            assert o.results==[QDialog.Accepted] and not o.calls
        finally:release.set()
