"""Rule-authoring Help and saved completion;temporary source stores only,no Root."""
from copy import deepcopy
from pathlib import Path
from threading import Event
import json
import pytest
from PySide6.QtCore import Qt,QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication,QPushButton,QMessageBox,QDialog
from shiboken6 import isValid
from qt_app import automation_page as ui
from test_learning_focused_help_ui import library,wait_for,capture


def make(scope,callback=None,*,merge=False):
    d=scope.show(ui.RuleEditorDialog(rule_type='Merge SDXL Tags' if merge else 'Always ignore SDXL Tag',sources=('red shirt','linen') if merge else ('red shirt',),target='outfit' if merge else '',known_tags=('red shirt','linen','outfit'),template_variables={'color':['red','blue']},save_callback=callback),size=(1000,800))
    assert hasattr(d,'help_button');return d

def state(d):return (d.values(),d._saving,d._saved_once,d._rule_completed,d._missing_tag_pending,d._missing_tag_request_values,deepcopy(d.variable_values),d.source_choice.currentText(),d.target.currentText())

def reading(d,fixture):
    QTest.mouseClick(d.help_button,Qt.LeftButton);guide=d.help_button._help_dialog
    QTest.mouseClick(next(b for b in guide.findChildren(QPushButton) if b.accessibleName()=='Open offline Learning Library'),Qt.LeftButton)
    wait_for(lambda:fixture[1] and fixture[1][-1]._task is None and fixture[1][-1]._reader is not None)
    return guide,fixture[1][-1]


def test_rule_article_exact_source_context():
    from qt_app.help_content import SECTION_HELP
    from qt_app.learning_help_search import LEARNING_CONTEXT_TOPICS
    x=json.loads(Path('resources/learning/bundled_topics.json').read_text(encoding='utf-8'));a=next(a for a in x['topics'] if a['topic_id']=='learning:automation-rule-authoring')
    assert a['body']==SECTION_HELP['automation-rule-authoring'] and LEARNING_CONTEXT_TOPICS['automation-rule-authoring']==a['topic_id'] and a['review_state']=='reviewed-source'
    for text in ['exactly one','at least two','Finish Saved Rule','Save Note','saved Tag','Generation prompt wildcards','Source scope']:assert text in a['body']

@pytest.mark.parametrize('theme',['dark','light'])
@pytest.mark.parametrize('merge',[False,True])
def test_visible_rule_help_find_return_preserves_draft(qt_test_scope,library,theme,merge):
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app,theme,False);d=make(qt_test_scope,merge=merge);before=state(d);group=theme+('-merge' if merge else '-screen');capture(d,group,'01_rule_choices')
    d.activateWindow();d.target.setFocus() if merge else d.source_choice.setFocus();QTest.keyClick(d,Qt.Key_F1);wait_for(lambda:d.help_button._help_dialog is not None);capture(d.help_button._help_dialog,group,'02_exact_rule_guide')
    guide,lib=reading(d,library);assert lib._context=='automation-rule-authoring' and lib._current.topic.topic_id=='learning:automation-rule-authoring';reader=lib._reader
    QTest.keyClick(reader.guide,Qt.Key_F,Qt.ControlModifier);QTest.keyClicks(reader.find_text,'Save');QTest.keyClick(reader.find_text,Qt.Key_Return);assert 'Match ' in reader.find_status.text();capture(reader,group,'03_find_saved_rule')
    QTest.mouseClick(next(b for b in reader.findChildren(QPushButton) if b.accessibleName()=='Return to Learning Library'),Qt.LeftButton);wait_for(lambda:not isValid(reader) or not reader.isVisible());lib.close();guide.close();assert state(d)==before
    # No callback:Accept returns a proposal,not saved publication.
    QTest.mouseClick(d.save_button,Qt.LeftButton);assert not d.isVisible() and d.result()==QDialog.Accepted and not d._saved_once

@pytest.mark.parametrize('route',['save','close','reject','accept','done','escape'])
def test_reading_veto_precedes_callback_and_flags(qt_test_scope,library,monkeypatch,route):
    calls=[];d=make(qt_test_scope,lambda *a:calls.append(a) or True);guide,lib=reading(d,library);lib._reader.close();lib.note.setPlainText('Synthetic rule note');before=state(d);monkeypatch.setattr(QMessageBox,'warning',lambda *a,**k:QMessageBox.Cancel)
    if route=='save':QTest.mouseClick(d.save_button,Qt.LeftButton)
    elif route=='done':d.done(7)
    elif route=='escape':d.activateWindow();QTest.keyClick(d,Qt.Key_Escape)
    else:getattr(d,route)()
    assert d.isVisible() and state(d)==before and not calls
    QTest.mouseClick(lib.save_note_button,Qt.LeftButton);wait_for(lambda:lib._task is None);assert not calls;QTest.mouseClick(d.save_button,Qt.LeftButton);assert len(calls)==1 and not d.isVisible()

@pytest.mark.parametrize('theme',['dark','light'])
def test_failed_note_and_real_search_drain_need_explicit_retry(qt_test_scope,library,monkeypatch,theme):
    import qt_app.learning_help_search as helper
    from core.learning_help_catalog import help_guide_topics
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app,theme,False);calls=[];d=make(qt_test_scope,lambda *a:calls.append(a) or True);guide,lib=reading(d,library);lib._reader.close();lib.note.setPlainText('Synthetic note');original=library[0].save_note
    monkeypatch.setattr(library[0],'save_note',lambda *a,**k:(_ for _ in ()).throw(ValueError('synthetic note failure')));QTest.mouseClick(lib.save_note_button,Qt.LeftButton);wait_for(lambda:lib._task is None);monkeypatch.setattr(QMessageBox,'warning',lambda *a,**k:QMessageBox.Cancel);QTest.mouseClick(d.save_button,Qt.LeftButton);assert not calls and not d._saving and not d._saved_once;capture(lib,theme+'-note','01_failed_note_retained')
    monkeypatch.setattr(library[0],'save_note',original);QTest.mouseClick(lib.save_note_button,Qt.LeftButton);wait_for(lambda:lib._task is None);lib.close()
    entered,release=Event(),Event();topics=help_guide_topics([('synthetic:rule','Synthetic rule','## Save\n\nReview.','synthetic:G24A')])
    def held(*a,**k):entered.set();assert release.wait(10);assert not k['should_continue']();raise InterruptedError('synthetic search drain')
    monkeypatch.setattr(helper,'bundled_help_topics',lambda:topics);monkeypatch.setattr(helper,'search_help_guides',held);QTest.mouseClick(next(b for b in guide.findChildren(QPushButton) if b.accessibleName()=='Search all local Help guides'),Qt.LeftButton);search=guide._learning_search_dialog
    try:
        QTest.keyClicks(search.query,'Save');QTest.keyClick(search.query,Qt.Key_Return);wait_for(entered.is_set);before=state(d);QTest.mouseClick(d.save_button,Qt.LeftButton);assert not calls and state(d)==before;capture(search,theme+'-search','01_wait_for_physical_search_return')
        release.set();wait_for(lambda:not isValid(search) or not search.isVisible());assert not calls;QTest.mouseClick(d.save_button,Qt.LeftButton);assert len(calls)==1 and not d.isVisible()
    finally:
        release.set()
        if isValid(search):wait_for(lambda:search._task is None)

@pytest.mark.parametrize('theme',['dark','light'])
@pytest.mark.parametrize('finish',['save','close','reject','done'])
def test_confirmed_callback_late_reading_locks_and_finishes_once(qt_test_scope,library,monkeypatch,theme,finish):
    from qt_app.theme import apply_theme
    from qt_app.learning_help_search import show_learning_library
    apply_theme(qt_test_scope.app,theme,False);calls=[];finished=[];created=[];monkeypatch.setattr(QMessageBox,'warning',lambda *a,**k:QMessageBox.Cancel)
    def callback(*args):
        calls.append(args);d.reject();d.close();d.accept();d.done(9);assert d.isVisible() and d._saving
        # Defensive component interleaving;normal reading is settled before callback.
        lib=show_learning_library(d,context='automation-rule-authoring');wait_for(lambda:lib._task is None and lib._reader is not None);lib._reader.close();lib.note.setPlainText('Synthetic late note');created.append(lib);return True
    d=make(qt_test_scope,callback,merge=True);d.finished.connect(finished.append);QTest.mouseClick(d.save_button,Qt.LeftButton)
    assert d.isVisible() and d._saved_once and not d._saving and not finished and d.save_button.text()=='Finish Saved Rule'
    assert all(not w.isEnabled() for w in [d.rule_type,d.source_panel,d.target,d.wildcard_panel,d.missing_tag_panel]);assert len(calls)==1
    if finish=='save':capture(d,theme+'-saved','01_known_saved_controls_locked')
    QTest.mouseClick(d.save_button,Qt.LeftButton);assert len(calls)==1 and not finished
    lib=created[0];QTest.mouseClick(lib.save_note_button,Qt.LeftButton);wait_for(lambda:lib._task is None)
    if finish=='save':QTest.mouseClick(d.save_button,Qt.LeftButton)
    elif finish=='done':d.done(QDialog.Rejected)
    else:getattr(d,finish)()
    assert not d.isVisible() and finished==[QDialog.Accepted] and len(calls)==1;d.accept();d.reject();assert finished==[QDialog.Accepted]


def test_callback_false_preserves_editable_correction_and_deliberate_retry(qt_test_scope,library):
    calls=[]
    def callback(*a):calls.append(a);return len(calls)>1
    d=make(qt_test_scope,callback);QTest.mouseClick(d.save_button,Qt.LeftButton);assert d.isVisible() and not d._saved_once and d.source_panel.isEnabled() and 'not confirmed saved' in d.save_status.text()
    QTest.mouseClick(d.save_button,Qt.LeftButton);assert not d.isVisible() and len(calls)==2

@pytest.mark.parametrize('theme',['dark','light'])
def test_template_choice_and_missing_tag_return_keep_rule_independent(qt_test_scope,library,theme):
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app,theme,False);calls=[];d=make(qt_test_scope,lambda *a:calls.append(a) or True,merge=True)
    d.target.setFocus();QTest.keyClick(d.target,Qt.Key_A,Qt.ControlModifier);QTest.keyClicks(d.target,'{color} shirt');assert d._valid_choice('{color} shirt') and not d._valid_choice('{unknown} shirt');before=state(d);guide,lib=reading(d,library);lib._reader.close();lib.close();guide.close();assert state(d)==before;capture(d,theme+'-advanced','01_template_review_after_reading')
    missing=['fixture new tag'];saved=[]
    def create(name,editor):saved.append(name);missing.clear();editor.rule_tag_created(object());return True
    d.configure_missing_tags(lambda:tuple(missing),create,lambda *a:None)
    QTest.mouseClick(d.create_missing_tag_button,Qt.LeftButton);assert saved==['fixture new tag'] and not calls
    d.reject();assert not calls and saved==['fixture new tag']

@pytest.mark.parametrize('theme',['dark','light'])
def test_actual_page_screening_save_readback_without_root(qt_test_scope,library,tmp_path,monkeypatch,theme):
    from test_automation_ownership import _page
    from qt_app.theme import apply_theme
    defaults=tmp_path/'defaults';defaults.mkdir()
    for name in ['automation_rules','categories','relationships','conflicts','modifiers','concepts']:(defaults/(name+'.json')).write_text('{}',encoding='utf-8')
    monkeypatch.setattr(ui,'DEFAULTS_DIR',defaults);apply_theme(qt_test_scope.app,theme,False);app,page,state=_page(monkeypatch,tmp_path);qt_test_scope.show(page,size=(1100,900));page.refresh();QTest.mouseClick(page.rule_goal_buttons['screen'],Qt.LeftButton)
    errors=[];seen=[];original=page.repository.user.save_verified;writes=[]
    def checked_save(*a,**k):assert page.repository.user.path.resolve().is_relative_to(tmp_path.resolve());writes.append(True);return original(*a,**k)
    monkeypatch.setattr(page.repository.user,'save_verified',checked_save)
    def drive():
        active=QApplication.activeModalWidget()
        try:
            assert isinstance(active,ui.RuleEditorDialog);seen.append(active)
            def pick():
                picker=QApplication.activeModalWidget()
                try:
                    from qt_app.rule_tag_editor import RuleTagPickerDialog
                    assert isinstance(picker,RuleTagPickerDialog);picker.palette.search.setFocus();QTest.keyClicks(picker.palette.search,'example');wait_for(picker.palette.query_outcome_action.isVisible);QTest.mouseClick(picker.palette.query_outcome_action,Qt.LeftButton)
                    assert picker.values()==('example',);capture(picker,theme+'-page','01_exact_tag_picker')
                    QTest.mouseClick(next(button for button in picker.findChildren(QPushButton) if button.text()=='Use This List'),Qt.LeftButton)
                except BaseException as exc:
                    errors.append(exc)
                    if picker:picker.reject()
            QTimer.singleShot(20,pick);QTest.mouseClick(active.source_tags_editor.add_button,Qt.LeftButton);assert not errors and active.values()[1]==['example']
            guide,lib=reading(active,library);lib._reader.close();lib.close();guide.close();assert not writes
            capture(active,theme+'-page','01_guided_screening_after_reading');QTest.mouseClick(active.save_button,Qt.LeftButton)
        except BaseException as exc:
            errors.append(exc)
            if active:active.reject()
    QTimer.singleShot(20,drive);QTest.mouseClick(page.add_rule_button,Qt.LeftButton);assert not errors,errors;assert len(seen)==len(writes)==1 and seen[0]._saved_once
    saved=json.loads(page.repository.user.path.read_text(encoding='utf-8'));assert any(r['tag']=='example' for r in saved['ignore_rules']);page.repository.load();page.refresh();assert any(r['tag']=='example' for r in page.repository.user.data['ignore_rules'])

    capture(page,theme+'-page','02_saved_screening_rule_inventory')
