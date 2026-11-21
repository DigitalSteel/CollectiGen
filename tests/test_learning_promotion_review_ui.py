"""Original promotion review with fabricated candidates and intercepted effects only."""
from pathlib import Path
from types import SimpleNamespace as NS
import os

import pytest
from PySide6.QtCore import Qt,QPoint
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog,QPushButton,QMessageBox
from shiboken6 import delete,isValid

from test_learning_focused_help_ui import library,wait_for,capture
from test_learning_setup_export_review_ui import Reading
from test_learning_guided_review_completion_ui import guided_source_font


@pytest.fixture
def promotion(qt_test_scope,monkeypatch,tmp_path):
    from core.paths import USER_DATA_DIR
    from core.knowledge_promotion import PromotionCandidate,KnowledgePromotionService
    from qt_app import knowledge_promotion_dialog as module
    assert USER_DATA_DIR.resolve()==Path(os.environ['TAG_MANAGER_PYTEST_USER_DATA_DIR']).resolve()
    actors=[];forbidden=[]
    def never(*a,**kw):forbidden.append(True);pytest.fail('Actual promotion/candidate/exclusion service forbidden')
    for method in ('__init__','candidates','apply','record_exclusions'):
        monkeypatch.setattr(KnowledgePromotionService,method,never)
    def make(selected=False,empty=False):
        candidates=[] if empty else [PromotionCandidate('synthetic-'+str(i),'tags',name,'Edited','Tag',{'setting':i},i!=1)
            for i,name in enumerate(('Synthetic Alpha','Synthetic Beta','Synthetic Gamma'))]
        calls=[];validations=[];questions=[];messages=[];warnings=[]
        def validate(chosen):validations.append(tuple(c.id for c in chosen));return list(warnings)
        def apply(chosen):
            calls.append(('apply',tuple(c.id for c in chosen)))
            return NS(promoted={'tags':len(chosen)},backup='Synthetic backup receipt only')
        def exclude(chosen):calls.append(('exclude',tuple(c.id for c in chosen)));return len(chosen)
        service=NS(validate=validate,apply=apply,record_exclusions=exclude,candidates=never)
        monkeypatch.setattr(module,'KnowledgePromotionService',lambda root:service)
        def question(*args,**kw):questions.append(args[1]);return QMessageBox.Yes
        monkeypatch.setattr(module.QMessageBox,'question',question)
        for name in ('information','warning','critical'):
            monkeypatch.setattr(module.QMessageBox,name,lambda *args,_name=name,**kw:messages.append((_name,args[1])))
        parent=QDialog();d=module.KnowledgePromotionDialog(tmp_path/'synthetic-unopened-root',parent,candidates=candidates,selected_fields_only=selected)
        qt_test_scope.show(d,size=(1180,760));finished=[];d.finished.connect(finished.append)
        o=NS(d=d,parent=parent,candidates=candidates,service=service,calls=calls,validations=validations,
            questions=questions,messages=messages,warnings=warnings,finished=finished,scope=qt_test_scope,module=module)
        actors.append(o);return o
    o=make();o.make=make;yield o
    assert not forbidden
    for a in reversed(actors):
        if isValid(a.d):
            for r in a.d.findChildren(Reading):r.refuse=False;r.close()
            delete(a.d)
        if isValid(a.parent):delete(a.parent)


def checks(d):return tuple(i.checkState(0) for i in d._items())
def set_check(d,i,value):d.tree.topLevelItem(i).setCheckState(0,value)
def act(o,kind):
    d=o.d
    if kind=='check':set_check(d,0,Qt.Unchecked)
    elif kind=='clear':d.set_all(False)
    elif kind=='recommended':d.check_recommended()
    elif kind=='filter':d.search.setText('Beta')
    elif kind=='apply':QTest.mouseClick(d.apply_button,Qt.LeftButton)
    elif kind=='exclude':QTest.mouseClick(d.exclude_button,Qt.LeftButton)
    else:raise AssertionError(kind)


@pytest.mark.parametrize('marker',['collectigenLearningLibraryOwner','collectigenLearningSearchOwner'])
@pytest.mark.parametrize('kind',['check','clear','recommended','filter','apply','exclude'])
def test_reading_refusal_precedes_selection_validation_confirmation_and_effects(promotion,kind,marker):
    o=promotion;before=checks(o.d);n=len(o.validations);r=Reading(o.d,marker)
    act(o,kind)
    assert checks(o.d)==before and o.d.search.text()=='' and not o.calls and not o.questions
    assert len(o.validations)==n and not o.finished
    r.refuse=False;r.close();o.scope.settle(2)
    assert checks(o.d)==before and not o.calls and not o.finished
    act(o,kind)
    if kind=='filter':assert o.d.search.text()=='Beta' and o.d.tree.topLevelItem(0).isHidden()
    elif kind in ('apply','exclude'):assert len(o.calls)==1 and o.finished==[QDialog.Accepted]
    elif kind!='recommended':assert checks(o.d)!=before


@pytest.mark.parametrize('kind',['accept','reject','done-accept','done-reject','escape','close'])
def test_result_routes_wait_for_reading_and_deliver_once(promotion,kind):
    o=promotion;d=o.d;r=Reading(d,'collectigenLearningLibraryOwner')
    def route():
        if kind=='escape':QTest.keyClick(d,Qt.Key_Escape)
        elif kind=='close':d.close()
        elif kind.startswith('done-'):d.done(QDialog.Accepted if kind=='done-accept' else QDialog.Rejected)
        else:getattr(d,kind)()
    route();assert not o.finished and not o.calls and d.isVisible()
    r.refuse=False;r.close();o.scope.settle(2);assert not o.finished
    route();assert o.finished==[QDialog.Accepted if kind in ('accept','done-accept') else QDialog.Rejected]
    d.accept();d.reject();assert len(o.finished)==1


@pytest.mark.parametrize('when',['reading','confirmation'])
@pytest.mark.parametrize('mutation',['candidate','payload','mapping','row-data','row-text','row-count','service','mode','parent'])
def test_source_drift_never_reaches_original_effect(promotion,monkeypatch,when,mutation):
    from qt_app import learning_help_search as helper
    o=promotion;d=o.d;other=QDialog();seen=[];settle=helper.close_learning_libraries
    def change():
        if mutation=='candidate':d.candidates=list(d.candidates)
        elif mutation=='payload':o.candidates[0].payload['setting']='changed'
        elif mutation=='mapping':d.by_id=dict(d.by_id)
        elif mutation=='row-data':d.tree.topLevelItem(0).setData(0,Qt.UserRole,'wrong')
        elif mutation=='row-text':d.tree.topLevelItem(0).setText(2,'Changed proposal')
        elif mutation=='row-count':d.tree.takeTopLevelItem(0)
        elif mutation=='service':d.service=NS()
        elif mutation=='mode':d.selected_fields_only=True
        else:d.setParent(other)
    if when=='reading':
        def close(owner):
            if owner is d and not seen:seen.append(True);change()
            return settle(owner)
        monkeypatch.setattr(helper,'close_learning_libraries',close)
    else:
        def question(*a,**kw):change();return QMessageBox.Yes
        monkeypatch.setattr(o.module.QMessageBox,'question',question)
    d.apply();assert not o.calls and not o.finished and not d.apply_button.isEnabled()
    d.reject();assert o.finished==[QDialog.Rejected]
    d.setParent(o.parent);delete(other)


@pytest.mark.parametrize('kind',['apply','exclude'])
def test_new_reading_during_confirmation_requires_explicit_retry(promotion,monkeypatch,kind):
    o=promotion;readers=[]
    def question(*a,**kw):readers.append(Reading(o.d,'collectigenLearningLibraryOwner'));return QMessageBox.Yes
    monkeypatch.setattr(o.module.QMessageBox,'question',question);act(o,kind)
    assert not o.calls and not o.finished
    readers[0].refuse=False;readers[0].close();o.scope.settle(2);assert not o.calls
    monkeypatch.setattr(o.module.QMessageBox,'question',lambda *a,**kw:QMessageBox.Yes)
    act(o,kind);assert len(o.calls)==1 and o.finished==[QDialog.Accepted]


@pytest.mark.parametrize('kind',['apply','exclude'])
def test_reentrant_confirmation_drops_nested_intents(promotion,monkeypatch,kind):
    o=promotion;d=o.d;before=checks(d)
    def question(*a,**kw):
        d.apply();d.record_exclusions();d.set_all(False);set_check(d,0,Qt.Unchecked)
        d.search.setText('Gamma');d.accept();d.reject()
        assert checks(d)==before and d.search.text()=='' and not o.calls and not o.finished
        return QMessageBox.Yes
    monkeypatch.setattr(o.module.QMessageBox,'question',question);act(o,kind)
    assert len(o.calls)==1 and o.finished==[QDialog.Accepted]


@pytest.mark.parametrize('kind',['apply','exclude'])
def test_known_success_survives_late_reading_without_replay(promotion,monkeypatch,kind):
    o=promotion;d=o.d;readers=[]
    def information(*a,**kw):readers.append(Reading(d,'collectigenLearningLibraryOwner'))
    monkeypatch.setattr(o.module.QMessageBox,'information',information);act(o,kind)
    outcome=d._promotion_outcome
    assert outcome is not None and len(o.calls)==1 and not o.finished and d.isVisible()
    assert ('Applied 2 reusable' if kind=='apply' else 'Recorded 1 exact') in d.validation.text()
    if kind=='apply':assert 'Synthetic backup receipt only' in d.validation.text()
    d.apply();d.record_exclusions();assert len(o.calls)==1 and d._promotion_outcome is outcome
    readers[0].refuse=False;readers[0].close();o.scope.settle(2);assert not o.finished
    d.reject();d.accept();assert o.finished==[QDialog.Rejected] and len(o.calls)==1


@pytest.mark.parametrize('kind',['apply','exclude'])
def test_uncertain_service_failure_holds_same_proposal_without_retry(promotion,monkeypatch,kind):
    o=promotion
    def fail(chosen):o.calls.append(('attempt',tuple(c.id for c in chosen)));raise OSError('Synthetic uncertain effect')
    monkeypatch.setattr(o.service,'apply' if kind=='apply' else 'record_exclusions',fail)
    act(o,kind);assert len(o.calls)==1 and o.d._promotion_uncertain and not o.finished
    o.d.apply();o.d.record_exclusions();assert len(o.calls)==1
    assert not o.d.apply_button.isEnabled() and not o.d.exclude_button.isEnabled()
    assert not o.d.tree.isEnabled() and not o.d.search.isEnabled()
    o.d.reject();assert o.finished==[QDialog.Rejected]


@pytest.mark.parametrize('name',['root','user','defaults'])
def test_changed_service_target_is_stale_even_when_service_identity_matches(promotion,name):
    o=promotion;setattr(o.service,name,Path('synthetic-other-target'))
    o.d.apply();assert not o.calls and not o.questions and o.d._promotion_stale
    assert not o.d.tree.isEnabled() and not o.d.search.isEnabled()
    o.d.reject();assert o.finished==[QDialog.Rejected]


@pytest.mark.parametrize('route',['apply','exclude','close'])
def test_reading_error_refuses_before_effect_and_releases_intent_guard(promotion,monkeypatch,route):
    from qt_app import learning_help_search as helper
    o=promotion;settle=helper.close_learning_libraries
    def fail(*a,**kw):raise RuntimeError('Synthetic reading completion unavailable')
    monkeypatch.setattr(helper,'close_learning_libraries',fail)
    if route=='close':o.d.reject()
    else:act(o,route)
    assert not o.calls and not o.finished and not o.questions and not o.d._promotion_busy
    monkeypatch.setattr(helper,'close_learning_libraries',settle)
    if route=='close':o.d.reject();assert o.finished==[QDialog.Rejected]
    else:act(o,route);assert len(o.calls)==1


def test_empty_warning_declined_and_selected_fields_mode_keep_original_authority(promotion,monkeypatch):
    o=promotion;d=o.d;d.set_all(False);d.apply();assert not o.questions and not o.calls
    d.check_recommended();o.warnings.append('Synthetic unresolved reference');d.apply();assert not o.questions and not o.calls
    o.warnings.clear();monkeypatch.setattr(o.module.QMessageBox,'question',lambda *a,**kw:QMessageBox.No)
    d.apply();d.record_exclusions();assert not o.calls and not o.finished
    o2=o.make(selected=True);assert not o2.d.exclude_button.isVisible();o2.d.record_exclusions();assert not o2.calls
    QTest.mouseClick(o2.d.apply_button,Qt.LeftButton);assert o2.calls==[('apply',('synthetic-0','synthetic-2'))]
    empty=o.make(empty=True);assert not empty.d.apply_button.isEnabled();empty.d.apply();assert not empty.calls


def test_original_checkbox_shift_range_space_bulk_and_filter_semantics(promotion):
    o=promotion;d=o.d;tree=d.tree
    def click(i,mod=Qt.NoModifier):
        rect=tree.visualItemRect(tree.topLevelItem(i));QTest.mouseClick(tree.viewport(),Qt.LeftButton,mod,QPoint(rect.left()+10,rect.center().y()));o.scope.settle(2)
    click(0);click(2,Qt.ShiftModifier);assert checks(d)==(Qt.Unchecked,Qt.Unchecked,Qt.Unchecked)
    tree.setCurrentItem(tree.topLevelItem(1));tree.setFocus();QTest.keyClick(tree,Qt.Key_Space)
    assert checks(d)==(Qt.Unchecked,Qt.Checked,Qt.Unchecked)
    QTest.mouseClick(next(b for b in d.findChildren(QPushButton) if b.text()=='Check Recommended'),Qt.LeftButton)
    assert checks(d)==(Qt.Checked,Qt.Unchecked,Qt.Checked)
    QTest.keyClicks(d.search,'Beta');assert d.tree.topLevelItem(0).isHidden() and checks(d)==(Qt.Checked,Qt.Unchecked,Qt.Checked)
    QTest.mouseClick(next(b for b in d.findChildren(QPushButton) if b.text()=='Clear Selection'),Qt.LeftButton)
    assert checks(d)==(Qt.Unchecked,Qt.Unchecked,Qt.Unchecked)


@pytest.mark.parametrize('failed_save',[False,True])
def test_real_independent_notes_refuse_effect_until_saved_and_deliberate_retry(promotion,library,monkeypatch,failed_save):
    from qt_app import learning_help_search as helper
    o=promotion;d=o.d;lib=helper.show_learning_library(d,context='safe-fix-review')
    wait_for(lambda:lib._task is None and lib._reader is not None);lib._reader.close()
    QTest.mouseClick(lib.notes_button,Qt.LeftButton);QTest.keyClicks(lib.note,'Synthetic promotion review note')
    saved=library[0].save_note
    monkeypatch.setattr(QMessageBox,'warning',lambda *a,**kw:QMessageBox.Cancel)
    if failed_save:
        def fail(*a,**kw):raise OSError('Synthetic note save failure')
        monkeypatch.setattr(library[0],'save_note',fail);QTest.mouseClick(lib.save_note_button,Qt.LeftButton);wait_for(lambda:lib._task is None)
    before=checks(d);set_check(d,0,Qt.Unchecked);d.apply()
    assert checks(d)==before and not o.calls and not o.questions and lib._note_dirty()
    monkeypatch.setattr(library[0],'save_note',saved);QTest.mouseClick(lib.save_note_button,Qt.LeftButton)
    wait_for(lambda:lib._task is None and not lib._note_dirty());lib.close();o.scope.settle(2);assert not o.calls
    QTest.mouseClick(d.apply_button,Qt.LeftButton);assert len(o.calls)==1


def test_real_active_help_search_drains_without_replaying_selection(promotion,monkeypatch):
    from threading import Event
    from core.learning_help_catalog import help_guide_topics
    from qt_app import learning_help_search as helper
    o=promotion;entered,release=Event(),Event()
    topics=help_guide_topics([('synthetic:promotion','Synthetic promotion','## Review\n\nSynthetic only.','synthetic:G88A')])
    def held(*a,**kw):
        entered.set();assert release.wait(10);assert not kw['should_continue']();raise InterruptedError('Synthetic stopped')
    monkeypatch.setattr(helper,'search_help_guides',held)
    search=helper.LearningHelpSearchDialog(o.d,topics=topics);o.scope.show(search,size=(800,550))
    try:
        QTest.keyClicks(search.query,'review');QTest.keyClick(search.query,Qt.Key_Return);wait_for(entered.is_set)
        before=checks(o.d);set_check(o.d,0,Qt.Unchecked);o.d.apply()
        assert checks(o.d)==before and not o.calls
        release.set();wait_for(lambda:not isValid(search) or not search.isVisible());assert checks(o.d)==before
        set_check(o.d,0,Qt.Unchecked);assert checks(o.d)!=(before)
    finally:
        release.set()
        if isValid(search):wait_for(lambda:search._task is None)


@pytest.mark.parametrize('theme',['light','dark'])
def test_promotion_source_states(promotion,theme,guided_source_font,monkeypatch):
    from qt_app.theme import apply_theme
    o=promotion;d=o.d;apply_theme(o.scope.app,theme);group=theme+'-promotion'
    capture(d,group,'01_review')
    r=Reading(d,'collectigenLearningLibraryOwner');d.set_all(False);capture(d,group,'02_reading_refused')
    r.refuse=False;r.close();d.set_all(False);capture(d,group,'03_empty')
    d.check_recommended();o.candidates[0].payload['setting']='changed';d.apply();capture(d,group,'04_stale')
    selected=o.make(selected=True);capture(selected.d,group,'05_selected_fields')
    readers=[]
    monkeypatch.setattr(selected.module.QMessageBox,'information',lambda *a,**kw:readers.append(Reading(selected.d,'collectigenLearningLibraryOwner')))
    QTest.mouseClick(selected.d.apply_button,Qt.LeftButton);readers[0].refuse=False;readers[0].close()
    capture(selected.d,group,'06_known_outcome')
    failed=o.make()
    def fail(chosen):raise OSError('Synthetic operation outcome unavailable')
    monkeypatch.setattr(failed.service,'apply',fail);QTest.mouseClick(failed.d.apply_button,Qt.LeftButton)
    capture(failed.d,group,'07_uncertain')
    exclusions=o.make();readers=[]
    monkeypatch.setattr(exclusions.module.QMessageBox,'information',lambda *a,**kw:readers.append(Reading(exclusions.d,'collectigenLearningLibraryOwner')))
    QTest.mouseClick(exclusions.d.exclude_button,Qt.LeftButton);readers[0].refuse=False;readers[0].close()
    capture(exclusions.d,group,'08_exclusions_completed')
