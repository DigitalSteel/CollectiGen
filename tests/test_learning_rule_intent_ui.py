"""Migration reading/proposal and temporary parent apply; no native Root/Reader."""
import json
from pathlib import Path
from threading import Event
import pytest
from PySide6.QtCore import Qt,QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication,QDialog,QPushButton,QMessageBox
from shiboken6 import isValid
from core.rule_intents import IMAGE_CORRECTION_REVIEW,TRAINING_PROJECTION
from qt_app import automation_page as ui
from test_learning_focused_help_ui import library,wait_for,capture
from test_rule_intent_migration import _service


def make(scope,tmp_path):
    root=tmp_path/'migration';root.mkdir()
    service,repository,knowledge,user_path,knowledge_path=_service(root)
    d=scope.show(ui.RuleIntentMigrationDialog(service,service.candidates()),size=(1000,800))
    return d,service,repository,knowledge,user_path,knowledge_path


def state(d):
    return (d.selections(),d.rules.currentItem().data(0,Qt.UserRole),
            {key:combo.currentData() for key,combo in d._combos.items()},
            d.preview.toPlainText(),d._completing,d._proposal_completed,d._accepted_selections)


def reading(d,fixture):
    QTest.mouseClick(d.help_button,Qt.LeftButton);guide=d.help_button._help_dialog
    QTest.mouseClick(next(b for b in guide.findChildren(QPushButton) if b.accessibleName()=='Open offline Learning Library'),Qt.LeftButton)
    wait_for(lambda:fixture[1] and fixture[1][-1]._task is None and fixture[1][-1]._reader is not None)
    return guide,fixture[1][-1]


def test_exact_migration_guide_and_context():
    from qt_app.help_content import SECTION_HELP
    from qt_app.learning_help_search import LEARNING_CONTEXT_TOPICS
    data=json.loads(Path('resources/learning/bundled_topics.json').read_text(encoding='utf-8'))
    article=next(a for a in data['topics'] if a['topic_id']=='learning:automation-rule-intent')
    assert article['body']==SECTION_HELP['automation-rule-intent']
    assert LEARNING_CONTEXT_TOPICS['automation-rule-intent']==article['topic_id']
    for text in ['Migrate Checked Rules','Save Note','normalized serialization','already closed','hypothetical','suggestion']:assert text in article['body']


@pytest.mark.parametrize('theme',['dark','light'])
def test_help_find_return_preserves_meanings_checks_preview_and_store(qt_test_scope,library,tmp_path,theme):
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app,theme,False);d,svc,repo,knowledge,user,kpath=make(qt_test_scope,tmp_path)
    original=(user.read_bytes(),kpath.read_bytes());capture(d,theme,'01_migration_entry')
    first=d.rules.topLevelItem(0);d.rules.setCurrentItem(first);d.rules.setFocus();QTest.keyClick(d.rules,Qt.Key_Space)
    combo=d._combos[first.data(0,Qt.UserRole)];combo.setFocus();QTest.keyClick(combo,Qt.Key_End)
    assert combo.currentData()==IMAGE_CORRECTION_REVIEW and first.checkState(0)==Qt.Unchecked
    before=state(d);capture(d,theme,'02_subset_and_correction_example')
    d.activateWindow();combo.setFocus();QTest.keyClick(d,Qt.Key_F1);wait_for(lambda:d.help_button._help_dialog is not None);capture(d.help_button._help_dialog,theme,'03_exact_intent_guide')
    guide,lib=reading(d,library);assert lib._context=='automation-rule-intent';reader=lib._reader
    QTest.keyClick(reader.guide,Qt.Key_F,Qt.ControlModifier);QTest.keyClicks(reader.find_text,'Migrate');QTest.keyClick(reader.find_text,Qt.Key_Return);assert 'Match ' in reader.find_status.text();capture(reader,theme,'04_find_migration')
    QTest.mouseClick(next(b for b in reader.findChildren(QPushButton) if b.accessibleName()=='Return to Learning Library'),Qt.LeftButton);wait_for(lambda:not isValid(reader) or not reader.isVisible());lib.close();guide.close()
    assert state(d)==before and (user.read_bytes(),kpath.read_bytes())==original
    QTest.mouseClick(d.apply_button,Qt.LeftButton);assert d.result()==QDialog.Accepted and d.selections()==before[0]
    assert (user.read_bytes(),kpath.read_bytes())==original  # Proposal alone never applies.


@pytest.mark.parametrize('route',['apply','accept','done','reject','close','escape'])
def test_reading_veto_precedes_even_empty_validation_and_result(qt_test_scope,library,tmp_path,monkeypatch,route):
    d,*_=make(qt_test_scope,tmp_path);finished=[];information=[]
    d.finished.connect(finished.append)
    for i in range(d.rules.topLevelItemCount()):d.rules.topLevelItem(i).setCheckState(0,Qt.Unchecked)
    guide,lib=reading(d,library);lib._reader.close();lib.note.setPlainText('Synthetic migration note');before=state(d)
    monkeypatch.setattr(QMessageBox,'warning',lambda *a,**k:QMessageBox.Cancel)
    monkeypatch.setattr(ui.QMessageBox,'information',lambda *a,**k:information.append(a[1]))
    if route=='apply':QTest.mouseClick(d.apply_button,Qt.LeftButton)
    elif route=='done':d.done(QDialog.Accepted)
    elif route=='escape':d.activateWindow();QTest.keyClick(d,Qt.Key_Escape)
    else:getattr(d,route)()
    assert d.isVisible() and state(d)==before and not finished and not information
    QTest.mouseClick(lib.save_note_button,Qt.LeftButton);wait_for(lambda:lib._task is None);assert not finished
    assert not lib._note_dirty(),lib.status.text()
    assert not d._completing and not d._proposal_completed and d.selections()=={},state(d)
    d.done(QDialog.Accepted);assert not finished and information==['Choose rules to migrate'],(state(d),lib.status.text(),lib.isVisible(),guide.isVisible())
    first=d.rules.topLevelItem(0);first.setCheckState(0,Qt.Checked);QTest.mouseClick(d.apply_button,Qt.LeftButton)
    assert finished==[QDialog.Accepted] and len(d.selections())==1


@pytest.mark.parametrize('route',['apply','accept','done'])
def test_accepted_selection_is_detached_and_delivered_once(qt_test_scope,library,tmp_path,route):
    d,svc,repo,knowledge,user,kpath=make(qt_test_scope,tmp_path);finished=[];before=state(d)[0];original=(user.read_bytes(),kpath.read_bytes());d.finished.connect(finished.append)
    if route=='apply':QTest.mouseClick(d.apply_button,Qt.LeftButton)
    elif route=='done':d.done(QDialog.Accepted)
    else:d.accept()
    assert finished==[QDialog.Accepted] and d._proposal_completed and d.selections()==before
    copy=d.selections();copy.clear();d.rules.topLevelItem(0).setCheckState(0,Qt.Unchecked)
    d._combos[d.rules.topLevelItem(0).data(0,Qt.UserRole)].setCurrentIndex(1)
    d.accept();d.reject();d.done(QDialog.Accepted)
    assert d.selections()==before and finished==[QDialog.Accepted] and (user.read_bytes(),kpath.read_bytes())==original


@pytest.mark.parametrize('theme',['dark','light'])
def test_failed_note_and_physical_search_return_require_deliberate_retry(qt_test_scope,library,tmp_path,monkeypatch,theme):
    import qt_app.learning_help_search as helper
    from core.learning_help_catalog import help_guide_topics
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app,theme,False);d,*_=make(qt_test_scope,tmp_path);finished=[];d.finished.connect(finished.append);guide,lib=reading(d,library);lib._reader.close();lib.note.setPlainText('Synthetic migration note');original=library[0].save_note
    monkeypatch.setattr(library[0],'save_note',lambda *a,**k:(_ for _ in ()).throw(ValueError('Synthetic note failure')));QTest.mouseClick(lib.save_note_button,Qt.LeftButton);wait_for(lambda:lib._task is None);monkeypatch.setattr(QMessageBox,'warning',lambda *a,**k:QMessageBox.Cancel)
    before=state(d);d.accept();assert state(d)==before and not finished;capture(lib,theme+'-reading','01_failed_note')
    monkeypatch.setattr(library[0],'save_note',original);QTest.mouseClick(lib.save_note_button,Qt.LeftButton);wait_for(lambda:lib._task is None);lib.close()
    entered,release=Event(),Event();topics=help_guide_topics([('synthetic:intent','Synthetic intent','## Migrate\n\nReview.','synthetic:G24C1')])
    def held(*a,**k):entered.set();assert release.wait(10);assert not k['should_continue']();raise InterruptedError('Synthetic physical search return')
    monkeypatch.setattr(helper,'bundled_help_topics',lambda:topics);monkeypatch.setattr(helper,'search_help_guides',held);QTest.mouseClick(next(b for b in guide.findChildren(QPushButton) if b.accessibleName()=='Search all local Help guides'),Qt.LeftButton);search=guide._learning_search_dialog
    try:
        QTest.keyClicks(search.query,'Migrate');QTest.keyClick(search.query,Qt.Key_Return);wait_for(entered.is_set);before=state(d);d.accept();assert state(d)==before and not finished;capture(search,theme+'-reading','02_wait_for_search_return')
        release.set();wait_for(lambda:not isValid(search) or not search.isVisible());assert not finished;QTest.mouseClick(d.apply_button,Qt.LeftButton);assert finished==[QDialog.Accepted]
    finally:
        release.set()
        if isValid(search):wait_for(lambda:search._task is None)


def migration_page(qt_test_scope,tmp_path,monkeypatch,theme):
    from test_automation_ownership import _page
    from qt_app.theme import apply_theme
    seed=tmp_path/'seed';seed.mkdir();svc,repo,knowledge,user,kpath=_service(seed)
    target=tmp_path/'user';target.mkdir();(target/'automation_rules.json').write_bytes(user.read_bytes());(target/'tags.json').write_bytes(kpath.read_bytes())
    defaults=tmp_path/'defaults';defaults.mkdir()
    for name in ['automation_rules','categories','relationships','conflicts','modifiers','concepts']:(defaults/(name+'.json')).write_text('{}',encoding='utf-8')
    monkeypatch.setattr(ui,'DEFAULTS_DIR',defaults);apply_theme(qt_test_scope.app,theme,False);app,page,_=_page(monkeypatch,tmp_path);qt_test_scope.show(page,size=(1100,900));page.refresh()
    assert page.intent_migration_review.isVisible();assert len(page.intent_migration.candidates())==3
    assert page.repository.user.path.resolve().is_relative_to(tmp_path.resolve()) and page.state.knowledge.path.resolve().is_relative_to(tmp_path.resolve())
    return page,defaults


@pytest.mark.parametrize('theme',['dark','light'])
def test_lightweight_page_migration_readback_restore_and_reopen(qt_test_scope,library,tmp_path,monkeypatch,theme):
    page,defaults=migration_page(qt_test_scope,tmp_path,monkeypatch,theme)
    before_user=json.loads(page.repository.user.path.read_text(encoding='utf-8'));before_knowledge=json.loads(page.state.knowledge.path.read_text(encoding='utf-8'));default_bytes=(defaults/'automation_rules.json').read_bytes();errors=[];chosen=[]
    def drive():
        d=QApplication.activeModalWidget()
        try:
            assert isinstance(d,ui.RuleIntentMigrationDialog)
            first=d.rules.topLevelItem(0);d.rules.setCurrentItem(first);d.rules.setFocus();QTest.keyClick(d.rules,Qt.Key_Space)
            last=d.rules.topLevelItem(2);d.rules.setCurrentItem(last);combo=d._combos[last.data(0,Qt.UserRole)];combo.setFocus();QTest.keyClick(combo,Qt.Key_End);assert combo.currentData()==IMAGE_CORRECTION_REVIEW
            chosen.append(d.selections());assert len(chosen[0])==2
            guide,lib=reading(d,library);lib._reader.close();lib.close();guide.close();capture(d,theme+'-page','01_review_before_apply');QTest.mouseClick(d.apply_button,Qt.LeftButton)
        except BaseException as exc:
            errors.append(exc)
            if d:d.reject()
    QTimer.singleShot(20,drive);QTest.mouseClick(page.intent_migration_review,Qt.LeftButton);assert not errors,errors
    operation=page.intent_migration.undoable_operation();assert operation is not None and operation.metadata['rules_classified']==2
    stored_user=json.loads(page.repository.user.path.read_text(encoding='utf-8'));stored_knowledge=json.loads(page.state.knowledge.path.read_text(encoding='utf-8'))
    assert 'intent' not in stored_user['merge_rules'][0] and stored_user['ignore_rules'][0]['intent']=='reject_incoming_evidence'
    assert stored_knowledge['merge_rules'][0]['intent']==IMAGE_CORRECTION_REVIEW and stored_knowledge['merge_rules'][0]['future_field']=={'keep':True}
    assert 'Migrated 2' in page.header.status.text();capture(page,theme+'-page','02_parent_saved_result')
    def restore():
        message=QApplication.activeModalWidget()
        try:
            assert isinstance(message,QMessageBox);capture(message,theme+'-page','03_restore_confirmation');QTest.mouseClick(message.button(QMessageBox.Yes),Qt.LeftButton)
        except BaseException as exc:
            errors.append(exc)
            if message:message.reject()
    QTimer.singleShot(20,restore);QTest.mouseClick(page.intent_migration_undo,Qt.LeftButton);assert not errors,errors
    assert json.loads(page.repository.user.path.read_text(encoding='utf-8'))==before_user
    assert json.loads(page.state.knowledge.path.read_text(encoding='utf-8'))==before_knowledge
    assert (defaults/'automation_rules.json').read_bytes()==default_bytes and len(page.intent_migration.candidates())==3
    capture(page,theme+'-page','04_parent_restored_result')
    def reopen():
        d=QApplication.activeModalWidget()
        try:assert isinstance(d,ui.RuleIntentMigrationDialog) and len(d.selections())==3;capture(d,theme+'-page','05_reopened_candidates');d.reject()
        except BaseException as exc:
            errors.append(exc)
            if d:d.reject()
    QTimer.singleShot(20,reopen);QTest.mouseClick(page.intent_migration_review,Qt.LeftButton);assert not errors,errors


@pytest.mark.parametrize('theme',['dark','light'])
@pytest.mark.parametrize('fault',['stale','second-store'])
def test_parent_apply_failure_preserves_data_and_reopens_current_candidates(qt_test_scope,library,tmp_path,monkeypatch,theme,fault):
    page,defaults=migration_page(qt_test_scope,tmp_path,monkeypatch,theme)
    user=page.repository.user.path;knowledge=page.state.knowledge.path;before_user=user.read_bytes();before_knowledge=knowledge.read_bytes();external=[];errors=[];reported=[]
    original=ui.QMessageBox.critical
    def report(*args,**kwargs):reported.append(args[2]);return original(*args,**kwargs)
    monkeypatch.setattr(ui.QMessageBox,'critical',report)
    if fault=='second-store':monkeypatch.setattr(page.state.knowledge,'save_verified',lambda **kwargs:(_ for _ in ()).throw(OSError('Synthetic later-store failure')))
    def drive():
        d=QApplication.activeModalWidget()
        try:
            assert isinstance(d,ui.RuleIntentMigrationDialog)
            first=d.rules.topLevelItem(0);combo=d._combos[first.data(0,Qt.UserRole)];combo.setFocus();QTest.keyClick(combo,Qt.Key_End);assert combo.currentData()==IMAGE_CORRECTION_REVIEW
            if fault=='stale':
                payload=json.loads(user.read_text(encoding='utf-8'));payload['unrelated_external_field']={'keep':True};user.write_text(json.dumps(payload,indent=2)+'\n',encoding='utf-8');external.append(user.read_bytes())
            QTest.mouseClick(d.apply_button,Qt.LeftButton)
        except BaseException as exc:
            errors.append(exc)
            if d:d.reject()
    QTimer.singleShot(20,drive);QTest.mouseClick(page.intent_migration_review,Qt.LeftButton);assert not errors,errors
    assert len(reported)==1 and ('changed after' in reported[0] if fault=='stale' else 'Synthetic later-store failure' in reported[0])
    assert user.read_bytes()==(external[0] if fault=='stale' else before_user) and knowledge.read_bytes()==before_knowledge
    assert page.intent_migration.undoable_operation() is None and len(page.intent_migration.candidates())==3
    from qt_app.components import window_status_footer
    footer=window_status_footer(page);qt_test_scope.settle(2)
    assert footer.notice.isVisible() and 'Rule intent was not migrated' in footer.details.toPlainText()
    if footer.details_button.isVisible():QTest.mouseClick(footer.details_button,Qt.LeftButton)
    capture(page,theme+'-'+fault,'01_owner_failure_current_data_preserved')
    def reopen():
        d=QApplication.activeModalWidget()
        try:
            assert isinstance(d,ui.RuleIntentMigrationDialog) and len(d.selections())==3
            first=d.rules.topLevelItem(0);assert d._combos[first.data(0,Qt.UserRole)].currentData()==TRAINING_PROJECTION
            capture(d,theme+'-'+fault,'02_current_review_not_old_draft');d.reject()
        except BaseException as exc:
            errors.append(exc)
            if d:d.reject()
    QTimer.singleShot(20,reopen);QTest.mouseClick(page.intent_migration_review,Qt.LeftButton);assert not errors,errors
