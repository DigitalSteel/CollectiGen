"""Tracked ignore-policy dialog; explicit synthetic settings/reading only."""
from pathlib import Path
from threading import Event
import json

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication,QDialog,QPushButton,QMessageBox
from shiboken6 import isValid

from qt_app.description_exclusions_dialog import DescriptionExclusionsDialog
from test_learning_focused_help_ui import library,wait_for,capture
from test_learning_dialog_owner_ui import discard_only_during_failure_cleanup


class Settings:
    """File-backed test adapter; not production AppSettings qualification."""
    def __init__(self,path,values=()):
        self.path=path;self.ignored_plain_language_sentences=list(values);self.saved=0;self.fail=False
        if not path.exists():path.write_text(json.dumps(self.payload()),encoding='utf-8')

    def payload(self):return {'ignored':self.ignored_plain_language_sentences,'unrelated':'preserved'}

    def save(self):
        if self.fail:raise OSError('synthetic settings refusal')
        self.path.write_text(json.dumps(self.payload()),encoding='utf-8');self.saved+=1


def narrow(dialog,text):
    dialog.search.setFocus();QTest.keyClick(dialog.search,Qt.Key_A,Qt.ControlModifier)
    if text:QTest.keyClicks(dialog.search,text)
    else:QTest.keyClick(dialog.search,Qt.Key_Backspace)


def make(scope,tmp_path,values=('Blue sky.','Warm light.')):
    settings=Settings(tmp_path/'synthetic-settings.json',values)
    dialog=scope.show(DescriptionExclusionsDialog(settings),size=(960,620))
    return dialog,settings


def prepare_hidden(dialog):
    narrow(dialog,'blue');QTest.mouseClick(dialog.check_all_button,Qt.LeftButton)
    narrow(dialog,'warm');QTest.mouseClick(dialog.check_all_button,Qt.LeftButton)
    assert dialog.selection_status.text()=='2 checked (1 hidden by search)'
    QTest.mouseClick(dialog.uncheck_all_button,Qt.LeftButton)
    assert dialog.selection_status.text()=='1 checked (1 hidden by search)'


def open_reading(dialog,library):
    guide=dialog.help_button._help_dialog
    QTest.mouseClick(next(b for b in guide.findChildren(QPushButton) if b.accessibleName()=='Open offline Learning Library'),Qt.LeftButton)
    wait_for(lambda:library[1] and library[1][0]._task is None and library[1][0]._reader is not None)
    return guide,library[1][0]


def test_ignores_article_exact_reviewed_body():
    from qt_app.help_content import SECTION_HELP
    from qt_app.learning_help_search import LEARNING_CONTEXT_TOPICS
    x=json.loads((Path(__file__).resolve().parents[1]/'resources/learning/bundled_topics.json').read_text(encoding='utf-8'))
    a=next(a for a in x['topics'] if a['topic_id']=='learning:description-ignores')
    assert a['body']==SECTION_HELP['description-ignores'] and a['review_state']=='reviewed-source'
    assert a['license']=='CC-BY-SA-4.0' and LEARNING_CONTEXT_TOPICS['description-ignores']==a['topic_id']
    for term in ['including those hidden','confirmed','raw source evidence','Restore Checked','Close']:
        assert term in a['body']


@pytest.mark.parametrize('theme',['dark','light'])
@pytest.mark.parametrize('entry',['button','f1'])
def test_visible_ignore_help_read_return_restore_exact_scope(qt_test_scope,library,tmp_path,theme,entry):
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app,theme,False);dialog,settings=make(qt_test_scope,tmp_path);prepare_hidden(dialog)
    group=theme+'-ignores';before=settings.path.read_bytes()
    sentinels={tmp_path/n:content for n,content in [('synthetic.tags.json',b'{"confirmed":"retained","raw":"exact"}'),('synthetic.txt',b'caption'),('synthetic.png',b'pixels')]}
    for p,content in sentinels.items():p.write_bytes(content)
    if entry=='f1':
        capture(dialog,group,'01_hidden_checked_scope');dialog.activateWindow();dialog.search.setFocus();wait_for(dialog.search.hasFocus)
        QTest.keyClick(dialog.search,Qt.Key_F1)
    else:QTest.mouseClick(dialog.help_button,Qt.LeftButton)
    wait_for(lambda:dialog.help_button._help_dialog is not None)
    if entry=='f1':capture(dialog.help_button._help_dialog,group,'02_exact_guide')
    guide,reading=open_reading(dialog,library);reader=reading._reader
    assert reading._context=='description-ignores' and reading._current.topic.topic_id=='learning:description-ignores'
    assert library[0].history()[0][0]=='learning:description-ignores'
    if entry=='f1':capture(reader,group,'03_qualified_restoration_article')
    QTest.keyClick(reader.guide,Qt.Key_F,Qt.ControlModifier);QTest.keyClicks(reader.find_text,'hidden');QTest.keyClick(reader.find_text,Qt.Key_Return)
    assert 'Match ' in reader.find_status.text()
    if entry=='f1':capture(reader,group,'04_find_hidden_scope')
    QTest.mouseClick(next(b for b in reader.findChildren(QPushButton) if b.accessibleName()=='Return to Learning Library'),Qt.LeftButton)
    wait_for(lambda:not isValid(reader) or not reader.isVisible());reading.close();guide.close()
    assert dialog.search.text()=='warm' and dialog.selection_status.text()=='1 checked (1 hidden by search)'
    assert settings.path.read_bytes()==before and settings.saved==0 and not dialog.changed
    if entry=='f1':capture(dialog,group,'05_scope_retained_after_reading')
    settings.ignored_plain_language_sentences.append('Late unrelated addition.')
    if entry=='button':narrow(dialog,'') # First-use guide recommendation; F1 case retains explained hidden scope.
    QTest.mouseClick(dialog.restore_button,Qt.LeftButton)
    expected=['Warm light.','Late unrelated addition.']
    assert settings.ignored_plain_language_sentences==expected and settings.saved==1 and dialog.changed
    assert json.loads(settings.path.read_text())=={'ignored':expected,'unrelated':'preserved'}
    for p,content in sentinels.items():assert p.read_bytes()==content
    if entry=='f1':capture(dialog,group,'06_exact_policy_saved')
    QTest.mouseClick(dialog.close_button,Qt.LeftButton);assert not dialog.isVisible()
    reopened=Settings(settings.path,json.loads(settings.path.read_text())['ignored'])
    review=qt_test_scope.show(DescriptionExclusionsDialog(reopened),size=(960,620))
    assert review.ignored_items.topLevelItemCount()==2 and not review.restore_button.isEnabled()
    review.close();assert reopened.saved==0


@pytest.mark.parametrize('theme',['dark','light'])
def test_empty_ignore_policy_keeps_help_available(qt_test_scope,library,tmp_path,theme):
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app,theme,False);dialog,settings=make(qt_test_scope,tmp_path,())
    assert dialog.empty_label.isVisible() and not dialog.restore_button.isEnabled()
    assert dialog.help_button.isEnabled();capture(dialog,theme+'-empty','01_empty_policy')
    QTest.mouseClick(dialog.close_button,Qt.LeftButton);assert settings.saved==0


@pytest.mark.parametrize('theme',['dark','light'])
def test_ignore_save_refusal_visible_warning_retains_selection_and_explicit_retry(qt_test_scope,library,tmp_path,theme):
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app,theme,False);dialog,settings=make(qt_test_scope,tmp_path);prepare_hidden(dialog)
    from qt_app.status_notifications import _footer_for_window
    settings.fail=True;before=settings.path.read_bytes();group=theme+'-restore-failure'
    QTest.mouseClick(dialog.restore_button,Qt.LeftButton)
    footer=_footer_for_window(dialog);assert footer is not None
    wait_for(footer.details_button.isVisible);QTest.mouseClick(footer.details_button,Qt.LeftButton)
    assert footer.details.isVisible() and 'synthetic settings refusal' in footer.details.toPlainText()
    capture(dialog,group,'01_settings_warning')
    assert settings.path.read_bytes()==before and settings.ignored_plain_language_sentences==['Blue sky.','Warm light.']
    assert settings.saved==0 and not dialog.changed and dialog.selection_status.text()=='1 checked (1 hidden by search)'
    capture(dialog,group,'02_checked_scope_after_failure');settings.fail=False
    QTest.mouseClick(dialog.restore_button,Qt.LeftButton)
    assert settings.saved==1 and settings.ignored_plain_language_sentences==['Warm light.']
    assert 'Checked incoming-description ignores were restored.' in footer.details.toPlainText()
    assert 'were not saved' not in footer.details.toPlainText()
    capture(dialog,group,'03_explicit_retry_saved');dialog.close()


@pytest.mark.parametrize('theme',['dark','light'])
def test_ignore_retry_reports_concurrent_noop_without_another_save(qt_test_scope,library,tmp_path,theme):
    from qt_app.theme import apply_theme
    from qt_app.status_notifications import _footer_for_window
    apply_theme(qt_test_scope.app,theme,False);dialog,settings=make(qt_test_scope,tmp_path);prepare_hidden(dialog)
    settings.fail=True;QTest.mouseClick(dialog.restore_button,Qt.LeftButton)
    settings.fail=False;settings.ignored_plain_language_sentences=['Warm light.'];settings.save()
    before=settings.path.read_bytes();QTest.mouseClick(dialog.restore_button,Qt.LeftButton)
    assert settings.saved==1 and settings.path.read_bytes()==before and not dialog.changed
    footer=_footer_for_window(dialog);wait_for(footer.details_button.isVisible)
    QTest.mouseClick(footer.details_button,Qt.LeftButton)
    assert 'No matching ignores remained to restore.' in footer.details.toPlainText()
    assert 'were not saved' not in footer.details.toPlainText()
    capture(dialog,theme+'-no-op-retry','01_current_policy_retained');dialog.close()


@pytest.mark.parametrize('route',['close','reject','escape','accept','done'])
def test_ignore_owner_note_refusal_then_saved_retry(qt_test_scope,library,tmp_path,monkeypatch,route):
    dialog,settings=make(qt_test_scope,tmp_path);prepare_hidden(dialog)
    QTest.mouseClick(dialog.help_button,Qt.LeftButton);guide,reading=open_reading(dialog,library);reading._reader.close()
    QTest.mouseClick(reading.notes_button,Qt.LeftButton);QTest.keyClicks(reading.note,'Exact incoming-policy note')
    monkeypatch.setattr(QMessageBox,'warning',lambda *a,**k:QMessageBox.Cancel)
    def finish():
        if route=='escape':dialog.activateWindow();dialog.search.setFocus();QTest.keyClick(dialog.search,Qt.Key_Escape)
        elif route=='done':dialog.done(7)
        else:getattr(dialog,route)()
    finish();assert dialog.isVisible() and settings.saved==0 and dialog.selection_status.text()=='1 checked (1 hidden by search)'
    save=library[0].save_note
    monkeypatch.setattr(library[0],'save_note',lambda *a,**k:(_ for _ in ()).throw(ValueError('synthetic note failure')))
    QTest.mouseClick(reading.save_note_button,Qt.LeftButton);wait_for(lambda:reading._task is None)
    assert 'synthetic note failure' in reading.status.text() and reading.note.toPlainText()=='Exact incoming-policy note'
    monkeypatch.setattr(library[0],'save_note',save)
    QTest.mouseClick(reading.save_note_button,Qt.LeftButton);wait_for(lambda:reading._task is None)
    finish();assert not dialog.isVisible() and settings.saved==0
    assert library[0].note('learning:description-ignores')=='Exact incoming-policy note'


@pytest.mark.parametrize('theme',['dark','light'])
def test_ignore_owner_waits_for_legacy_search_return(qt_test_scope,library,tmp_path,monkeypatch,theme):
    import qt_app.learning_help_search as ui
    from core.learning_help_catalog import help_guide_topics
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app,theme,False);group=theme+'-ignore-search'
    topics=help_guide_topics([('synthetic:ignore','Synthetic ignore guide','## Review\n\nRestore checked scope.','synthetic:G17')])
    entered,release=Event(),Event()
    def held(*a,**k):
        entered.set();assert release.wait(10);assert not k['should_continue']();raise InterruptedError('synthetic drain')
    monkeypatch.setattr(ui,'bundled_help_topics',lambda:topics);monkeypatch.setattr(ui,'search_help_guides',held)
    dialog,settings=make(qt_test_scope,tmp_path);prepare_hidden(dialog)
    QTest.mouseClick(dialog.help_button,Qt.LeftButton);guide=dialog.help_button._help_dialog
    QTest.mouseClick(next(b for b in guide.findChildren(QPushButton) if b.accessibleName()=='Search all local Help guides'),Qt.LeftButton);search=guide._learning_search_dialog
    try:
        QTest.keyClicks(search.query,'restore');QTest.keyClick(search.query,Qt.Key_Return);wait_for(entered.is_set)
        capture(search,group,'01_search_pending');dialog.close()
        assert dialog.isVisible() and search._task is not None;capture(search,group,'02_owner_waits_for_search')
        release.set();wait_for(lambda:not isValid(search) or not search.isVisible())
        assert dialog.isVisible() and settings.saved==0 and dialog.selection_status.text()=='1 checked (1 hidden by search)'
        QTest.mouseClick(dialog.close_button,Qt.LeftButton);assert not dialog.isVisible()
    finally:
        release.set()
        if isValid(search):wait_for(lambda:search._task is None)
        dialog.reject()
