"""Exact supplied-caption Help only; no actual captioner,Setup or private data."""
from copy import deepcopy
from pathlib import Path
from threading import Event
import json
import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QPushButton,QMessageBox
from shiboken6 import isValid
from test_learning_caption_lifetime_ui import explicit_policy,make,snapshot,cleared,finish
from test_learning_focused_help_ui import library,wait_for,capture

def reading_from_help(d,library):
    guide=d.help_button._help_dialog
    QTest.mouseClick(next(b for b in guide.findChildren(QPushButton) if b.accessibleName()=='Open offline Learning Library'),Qt.LeftButton)
    wait_for(lambda:library[1] and library[1][0]._task is None and library[1][0]._reader is not None)
    return guide,library[1][0]

def test_caption_review_article_matches_exact_section_and_context():
    from qt_app.help_content import SECTION_HELP
    from qt_app.learning_help_search import LEARNING_CONTEXT_TOPICS
    data=json.loads((Path(__file__).resolve().parents[1]/'resources/learning/bundled_topics.json').read_text(encoding='utf-8'))
    a=next(a for a in data['topics'] if a['topic_id']=='learning:caption-quality-review')
    assert a['body']==SECTION_HELP['caption-quality-review'] and LEARNING_CONTEXT_TOPICS['caption-quality-review']==a['topic_id']
    assert a['review_state']=='reviewed-source' and a['license']=='CC-BY-SA-4.0'
    for text in ['Reveal Modes','Reveal Limits','not quality rankings','no quality-score','explicitly retry Close','not a secure-memory-erasure guarantee','does not guarantee that every image is hidden']:
        assert text in a['body']

@pytest.mark.parametrize('theme',['dark','light'])
@pytest.mark.parametrize('kind',['memory_mode','token_limit'])
@pytest.mark.parametrize('entry',['button','f1'])
def test_visible_caption_help_read_return_retains_sample_order_and_reveal(qt_test_scope,library,tmp_path,theme,kind,entry):
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app,theme,False);d,parent,comparison,paths=make(qt_test_scope,tmp_path,kind);original=deepcopy(comparison);images=[p.read_bytes() for p in paths];settings=vars(d.settings).copy();group=theme+'-'+kind
    if entry=='f1':capture(d,group,'01_blinded_comparison')
    QTest.mouseClick(d.reveal_button,Qt.LeftButton);assert d.revealed=={0}
    QTest.mouseClick(d.next_button,Qt.LeftButton);assert d.current_index==1 and d.caption_groups[0].title()=='Caption A' and d.reveal_button.isEnabled()
    before=snapshot(d)
    if entry=='f1':
        d.activateWindow();d.caption_texts[1].setFocus();wait_for(d.caption_texts[1].hasFocus);QTest.keyClick(d.caption_texts[1],Qt.Key_F1)
    else:QTest.mouseClick(d.help_button,Qt.LeftButton)
    wait_for(lambda:d.help_button._help_dialog is not None)
    if entry=='f1':capture(d.help_button._help_dialog,group,'02_exact_comparison_guide')
    guide,reading=reading_from_help(d,library);reader=reading._reader
    assert reading._context=='caption-quality-review' and reading._current.topic.topic_id=='learning:caption-quality-review'
    QTest.keyClick(reader.guide,Qt.Key_F,Qt.ControlModifier);QTest.keyClicks(reader.find_text,'Reveal');QTest.keyClick(reader.find_text,Qt.Key_Return);assert 'Match ' in reader.find_status.text()
    if entry=='f1':capture(reader,group,'03_qualified_find_reveal')
    QTest.mouseClick(next(b for b in reader.findChildren(QPushButton) if b.accessibleName()=='Return to Learning Library'),Qt.LeftButton)
    wait_for(lambda:not isValid(reader) or not reader.isVisible());reading.close();guide.close();assert snapshot(d)==before
    if entry=='f1':capture(d,group,'04_returned_sample_still_blinded')
    QTest.mouseClick(d.reveal_button,Qt.LeftButton);assert d.revealed=={0,1}
    QTest.mouseClick(d.previous_button,Qt.LeftButton);assert d.current_index==0 and not d.reveal_button.isEnabled() and ' — ' in d.caption_groups[0].title()
    if entry=='f1':capture(d,group,'05_previous_reveal_preserved')
    assert comparison==original and [p.read_bytes() for p in paths]==images and vars(d.settings)==settings
    finish(d,'button');assert isValid(d) and d.parentWidget() is parent and not d.isVisible();cleared(d)

@pytest.mark.parametrize('theme',['dark','light'])
def test_real_caption_help_note_failed_save_refuses_cleanup(qt_test_scope,library,tmp_path,monkeypatch,theme):
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app,theme,False);d,_,_,_=make(qt_test_scope,tmp_path,'token_limit');QTest.mouseClick(d.reveal_button,Qt.LeftButton);before=snapshot(d);calls=[];discard=d.discard_sensitive_state
    def tracked():calls.append('clear');discard()
    monkeypatch.setattr(d,'discard_sensitive_state',tracked)
    QTest.mouseClick(d.help_button,Qt.LeftButton);guide,reading=reading_from_help(d,library);reading._reader.close()
    QTest.mouseClick(reading.notes_button,Qt.LeftButton);QTest.keyClicks(reading.note,'Synthetic caption review note')
    monkeypatch.setattr(QMessageBox,'warning',lambda *a,**k:QMessageBox.Cancel)
    for route in ('close','reject','done','accept'):
        finish(d,route);assert d.isVisible() and snapshot(d)==before and not calls
    save=library[0].save_note;monkeypatch.setattr(library[0],'save_note',lambda *a,**k:(_ for _ in ()).throw(ValueError('synthetic caption note refusal')))
    QTest.mouseClick(reading.save_note_button,Qt.LeftButton);wait_for(lambda:reading._task is None);finish(d,'close');assert d.isVisible() and snapshot(d)==before and not calls
    capture(reading,theme+'-note','01_failed_save_preserves_comparison')
    monkeypatch.setattr(library[0],'save_note',save);QTest.mouseClick(reading.save_note_button,Qt.LeftButton);wait_for(lambda:reading._task is None)
    finish(d,'close');assert not d.isVisible() and calls;cleared(d);assert library[0].note('learning:caption-quality-review')=='Synthetic caption review note'

@pytest.mark.parametrize('theme',['dark','light'])
def test_real_caption_help_search_physical_return_before_cleanup(qt_test_scope,library,tmp_path,monkeypatch,theme):
    import qt_app.learning_help_search as ui
    from core.learning_help_catalog import help_guide_topics
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app,theme,False);entered,release=Event(),Event();topics=help_guide_topics([('synthetic:comparison','Synthetic caption reading','## Captions\n\nReveal before closing.','synthetic:G21B')])
    def held(*a,**k):entered.set();assert release.wait(10);assert not k['should_continue']();raise InterruptedError('synthetic caption Help drain')
    monkeypatch.setattr(ui,'bundled_help_topics',lambda:topics);monkeypatch.setattr(ui,'search_help_guides',held)
    d,_,_,_=make(qt_test_scope,tmp_path);QTest.mouseClick(d.reveal_button,Qt.LeftButton);before=snapshot(d);QTest.mouseClick(d.help_button,Qt.LeftButton);guide=d.help_button._help_dialog
    QTest.mouseClick(next(b for b in guide.findChildren(QPushButton) if b.accessibleName()=='Search all local Help guides'),Qt.LeftButton);search=guide._learning_search_dialog
    try:
        QTest.keyClicks(search.query,'caption');QTest.keyClick(search.query,Qt.Key_Return);wait_for(entered.is_set)
        finish(d,'close');assert d.isVisible() and search._task is not None and snapshot(d)==before;capture(search,theme+'-search','01_close_waits_for_physical_return')
        release.set();wait_for(lambda:not isValid(search) or not search.isVisible());assert d.isVisible() and snapshot(d)==before
        finish(d,'close');assert not d.isVisible();cleared(d)
    finally:
        release.set()
        if isValid(search):wait_for(lambda:search._task is None)
        d.reject()
