"""Actual preferred-description dialog; synthetic services/temporary reading only."""
from pathlib import Path
from threading import Event
from types import SimpleNamespace
import json

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QPushButton,QMessageBox
from shiboken6 import isValid

from core.preferred_caption_preparation import (
    PreferredCaptionPreparationItem,PreferredCaptionPreparationPreview,
    PreferredCaptionPreparationApplyItem,PreferredCaptionPreparationApplyResult)
from qt_app.preferred_caption_preparation_dialog import PreferredCaptionPreparationDialog
from test_learning_focused_help_ui import library,wait_for,capture
from test_learning_dialog_owner_ui import discard_only_during_failure_cleanup


class Service:
    def __init__(self,paths):
        self.paths=tuple(paths);self.calls=[]
        self.result=PreferredCaptionPreparationPreview('synthetic/preferred','revision-1',[
            PreferredCaptionPreparationItem(paths[0],'synthetic-a','fill_empty',detail='Exact attributable saved evidence.',preferred_model_id='synthetic/preferred'),
            PreferredCaptionPreparationItem(paths[1],'synthetic-b','needs_review',detail='Manual correction retained.',preferred_model_id='synthetic/preferred')])

    def recover_interrupted(self):raise AssertionError('No legacy recovery')

    def preview(self,paths,**kwargs):
        assert tuple(paths)==self.paths
        self.calls.append(('preview',kwargs['history_operation'].operation_id));return self.result

    def apply(self,preview,**kwargs):
        assert preview is self.result
        self.calls.append(('apply',kwargs['history_operation'].operation_id))
        return PreferredCaptionPreparationApplyResult(items=[
            PreferredCaptionPreparationApplyItem(self.paths[0],'changed'),
            PreferredCaptionPreparationApplyItem(self.paths[1],'held')],history_operation_id='synthetic-history')


def make(scope,tmp_path,service_type=Service):
    paths=(tmp_path/'synthetic-empty.png',tmp_path/'synthetic-corrected.png')
    service=service_type(paths);opened=[];captured=[]
    def history(images):
        captured.append(tuple(images));return SimpleNamespace(operation_id='synthetic-history')
    dialog=PreferredCaptionPreparationDialog(service,paths,history_operation_factory=history,
        history_opener=lambda *args:opened.append(args))
    scope.show(dialog,size=(1080,740))
    return dialog,service,paths,opened,captured


def reading_for(dialog,library):
    guide=dialog.help_button._help_dialog
    QTest.mouseClick(next(b for b in guide.findChildren(QPushButton) if b.accessibleName()=='Open offline Learning Library'),Qt.LeftButton)
    wait_for(lambda:library[1] and library[1][0]._task is None and library[1][0]._reader is not None)
    return guide,library[1][0]


def test_preferred_article_exact_scope_and_original_corpus():
    from qt_app.help_content import SECTION_HELP
    from qt_app.learning_help_search import LEARNING_CONTEXT_TOPICS
    x=json.loads((Path(__file__).resolve().parents[1]/'resources/learning/bundled_topics.json').read_text(encoding='utf-8'))
    a=next(a for a in x['topics'] if a['topic_id']=='learning:preferred-descriptions')
    assert a['body']==SECTION_HELP['preferred-descriptions']
    assert LEARNING_CONTEXT_TOPICS['preferred-descriptions']==a['topic_id']
    assert a['review_state']=='reviewed-source' and a['license']=='CC-BY-SA-4.0'
    for text in ['Apply Eligible Descriptions','Needs review','Review Preparation Changes','TXT','does not run a model']:
        assert text in a['body']


@pytest.mark.parametrize('theme',['dark','light'])
@pytest.mark.parametrize('entry',['button','f1'])
def test_preferred_visible_help_read_return_apply_exact_history(qt_test_scope,library,tmp_path,theme,entry):
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app,theme,False)
    dialog,service,paths,opened,captured=make(qt_test_scope,tmp_path)
    wait_for(lambda:dialog._task is None and dialog.preview is not None)
    preview=dialog.preview;group=theme+'-preferred'
    if entry=='f1':
        capture(dialog,group,'01_attribution_preview')
        dialog.activateWindow();dialog.details.setFocus();wait_for(dialog.details.hasFocus)
        QTest.keyClick(dialog.details,Qt.Key_F1)
    else:QTest.mouseClick(dialog.help_button,Qt.LeftButton)
    wait_for(lambda:dialog.help_button._help_dialog is not None)
    if entry=='f1':capture(dialog.help_button._help_dialog,group,'02_exact_guide')
    guide,reading=reading_for(dialog,library);reader=reading._reader
    assert reading._context=='preferred-descriptions' and reading._current.topic.topic_id=='learning:preferred-descriptions'
    assert library[0].history()[0][0]=='learning:preferred-descriptions'
    if entry=='f1':capture(reader,group,'03_attribution_article')
    QTest.keyClick(reader.guide,Qt.Key_F,Qt.ControlModifier);QTest.keyClicks(reader.find_text,'TXT')
    QTest.keyClick(reader.find_text,Qt.Key_Return)
    assert 'Match ' in reader.find_status.text()
    if entry=='f1':capture(reader,group,'04_find_caption_boundary')
    QTest.mouseClick(next(b for b in reader.findChildren(QPushButton) if b.accessibleName()=='Return to Learning Library'),Qt.LeftButton)
    wait_for(lambda:not isValid(reader) or not reader.isVisible())
    reading.close();guide.close()
    assert dialog.preview is preview and dialog.images==paths and service.calls==[('preview','synthetic-history')]
    QTest.mouseClick(dialog.apply_button,Qt.LeftButton);wait_for(lambda:dialog._task is None and dialog.result is not None)
    assert service.calls==[('preview','synthetic-history'),('apply','synthetic-history')]
    assert dialog.changed_paths()==paths[:1] and dialog.details.topLevelItem(1).text(1)=='Held for review'
    assert captured==[paths]
    if entry=='f1':capture(dialog,group,'05_saved_and_held_result')
    QTest.mouseClick(dialog.undo_button,Qt.LeftButton);assert opened==[(paths,'synthetic-history')]
    QTest.mouseClick(dialog.cancel_button,Qt.LeftButton);assert not dialog.isVisible()


@pytest.mark.parametrize('route',['cancel','reject','close'])
@pytest.mark.parametrize('theme',['dark','light'])
def test_preferred_pending_reading_refusal_precedes_cancel_then_physical_return(qt_test_scope,library,tmp_path,monkeypatch,route,theme):
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app,theme,False);group=theme+'-pending-preparation'
    entered,release=Event(),Event();cancelled=[]
    class Held(Service):
        def preview(self,paths,**kwargs):
            entered.set();assert release.wait(10)
            cancelled.append(kwargs['should_cancel']())
            result=super().preview(paths,**kwargs);result.cancelled=True;return result
    dialog,service,paths,opened,captured=make(qt_test_scope,tmp_path,Held)
    wait_for(entered.is_set)
    if route=='cancel':capture(dialog,group,'01_preview_pending')
    QTest.mouseClick(dialog.help_button,Qt.LeftButton)
    guide,reading=reading_for(dialog,library);reading._reader.close()
    QTest.mouseClick(reading.notes_button,Qt.LeftButton);QTest.keyClicks(reading.note,'Exact retained preparation note')
    monkeypatch.setattr(QMessageBox,'warning',lambda *a,**k:QMessageBox.Cancel)
    def close():
        if route=='cancel':QTest.mouseClick(dialog.cancel_button,Qt.LeftButton)
        else:getattr(dialog,route)()
    try:
        close();assert dialog.isVisible() and dialog._task is not None and dialog.cancel_button.isEnabled()
        assert not dialog._cancel_requested and dialog._progress_timer.isActive()
        if route=='cancel':capture(reading,group,'02_note_refuses_cancellation')
        save=library[0].save_note
        monkeypatch.setattr(library[0],'save_note',lambda *a,**k:(_ for _ in ()).throw(ValueError('synthetic note failure')))
        QTest.mouseClick(reading.save_note_button,Qt.LeftButton);wait_for(lambda:reading._task is None)
        assert 'synthetic note failure' in reading.status.text() and reading.note.toPlainText()=='Exact retained preparation note'
        monkeypatch.setattr(library[0],'save_note',save)
        QTest.mouseClick(reading.save_note_button,Qt.LeftButton);wait_for(lambda:reading._task is None)
        close();assert dialog.isVisible() and not dialog.cancel_button.isEnabled()
        assert 'Cancelling safely' in dialog.activity_scope.text() and dialog._progress_timer.isActive()
        if route=='cancel':capture(dialog,group,'03_cancelling_before_physical_return')
        release.set();wait_for(lambda:dialog._task is None)
        assert cancelled==[True] and dialog.isVisible() and dialog.result is None
        assert not dialog._progress_timer.isActive() and not dialog.activity.active
        assert not dialog.apply_button.isEnabled() and service.calls==[('preview','synthetic-history')]
        if route=='cancel':capture(dialog,group,'04_stopped_with_no_apply')
        close();assert not dialog.isVisible()
    finally:
        release.set();wait_for(lambda:dialog._task is None)
        monkeypatch.setattr(QMessageBox,'warning',lambda *a,**k:QMessageBox.Discard)
        dialog.reject()


@pytest.mark.parametrize('theme',['dark','light'])
@pytest.mark.parametrize('phase',['preview','apply'])
@pytest.mark.parametrize('outcome',['complete-known-total','failed-unknown-total'])
def test_preferred_real_worker_elapsed_activity_and_terminal_stop(qt_test_scope,library,tmp_path,monkeypatch,theme,phase,outcome):
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app,theme,False)
    entered,release=Event(),Event();errors=[]
    known=outcome=='complete-known-total';group=theme+'-'+phase+'-'+outcome
    def hold(kwargs):
        if known:kwargs['progress'](1,2,'Synthetic first image checked')
        entered.set();assert release.wait(10)
        if not known:raise ValueError('synthetic preparation failure')
    class Held(Service):
        def preview(self,paths,**kwargs):
            if phase=='preview':hold(kwargs)
            return super().preview(paths,**kwargs)
        def apply(self,preview,**kwargs):
            if phase=='apply':hold(kwargs)
            return super().apply(preview,**kwargs)
    import qt_app.preferred_caption_preparation_dialog as ui
    from qt_app.status_notifications import _footer_for_window
    warning = ui.QMessageBox.warning
    def retain_visible_warning(*args):
        assert _footer_for_window(args[0]) is not None, 'Use the actual passive footer; no native modal.'
        errors.append(args[2])
        return warning(*args)
    monkeypatch.setattr(ui.QMessageBox,'warning',retain_visible_warning)
    dialog,service,paths,opened,captured=make(qt_test_scope,tmp_path,Held)
    try:
        if phase=='apply':
            wait_for(lambda:dialog._task is None and dialog.preview is not None)
            QTest.mouseClick(dialog.apply_button,Qt.LeftButton)
        wait_for(entered.is_set)
        wait_for(lambda:'Elapsed 1s' in dialog.activity_scope.text())
        assert dialog.activity_scope.isVisible() and dialog._progress_timer.isActive()
        assert ('Saving eligible' if phase=='apply' else 'Checking selected') in dialog.activity_scope.text()
        if known:
            assert dialog.progress.isVisible() and dialog.progress.value()==1 and dialog.progress.maximum()==2
            assert not dialog.activity.active and not dialog.activity.isVisible()
        else:
            assert dialog.activity.active and dialog.activity.isVisible() and not dialog.progress.isVisible()
            assert 'Total not yet known' in dialog.activity_scope.text()
        capture(dialog,group,'01_live_phase_scope_elapsed')
        release.set();wait_for(lambda:dialog._task is None)
        assert not dialog._progress_timer.isActive() and not dialog.activity.active and not dialog.activity_scope.isVisible()
        assert bool(errors)==(not known)
        if errors:
            assert errors==['synthetic preparation failure'] and not dialog.apply_button.isEnabled()
            footer=_footer_for_window(dialog)
            wait_for(footer.details_button.isVisible)
            QTest.mouseClick(footer.details_button,Qt.LeftButton)
            assert footer.details.isVisible() and 'synthetic preparation failure' in footer.details.toPlainText()
        capture(dialog,group,'02_terminal_feedback_stopped')
        dialog.close();assert not dialog.isVisible()
    finally:
        release.set();wait_for(lambda:dialog._task is None);dialog.reject()


@pytest.mark.parametrize('theme',['dark','light'])
def test_preferred_close_waits_for_real_legacy_search_return(qt_test_scope,library,tmp_path,monkeypatch,theme):
    import qt_app.learning_help_search as ui
    from core.learning_help_catalog import help_guide_topics
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app,theme,False);group=theme+'-preferred-search'
    topics=help_guide_topics([('synthetic:preferred','Synthetic preferred guide','## Review\n\nAttribution review.','synthetic:G14')])
    entered,release=Event(),Event()
    def held(*a,**k):
        entered.set();assert release.wait(10);assert not k['should_continue']();raise InterruptedError('synthetic drain')
    monkeypatch.setattr(ui,'bundled_help_topics',lambda:topics);monkeypatch.setattr(ui,'search_help_guides',held)
    dialog,service,paths,opened,captured=make(qt_test_scope,tmp_path)
    wait_for(lambda:dialog._task is None and dialog.preview is not None)
    QTest.mouseClick(dialog.help_button,Qt.LeftButton);guide=dialog.help_button._help_dialog
    QTest.mouseClick(next(b for b in guide.findChildren(QPushButton) if b.accessibleName()=='Search all local Help guides'),Qt.LeftButton)
    search=guide._learning_search_dialog
    try:
        QTest.keyClicks(search.query,'review');QTest.keyClick(search.query,Qt.Key_Return);wait_for(entered.is_set)
        capture(search,group,'01_search_pending')
        dialog.close();assert dialog.isVisible() and search._task is not None
        capture(search,group,'02_owner_waits_for_search')
        release.set();wait_for(lambda:not isValid(search) or not search.isVisible())
        assert dialog.isVisible() and service.calls==[('preview','synthetic-history')]
        QTest.mouseClick(dialog.cancel_button,Qt.LeftButton);assert not dialog.isVisible()
    finally:
        release.set()
        if isValid(search):wait_for(lambda:search._task is None)
        dialog.reject()
