"""Exact safe-fix guidance in original review;no maintenance execution."""
from pathlib import Path
import json,pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QPushButton,QMessageBox
from test_learning_safe_fix_review_ui import review,checks,set_check
from test_learning_setup_export_review_ui import Reading,read,scroll
from test_learning_focused_help_ui import library,wait_for,capture
from test_learning_guided_review_completion_ui import guided_source_font


def test_exact_safe_fix_body_and_context():
    from qt_app.help_content import SECTION_HELP
    from qt_app.learning_help_search import LEARNING_CONTEXT_TOPICS
    current=json.loads(Path('resources/learning/bundled_topics.json').read_bytes())
    a=next(t for t in current['topics'] if t['topic_id']=='learning:safe-fix-review')
    assert a['body']==SECTION_HELP['safe-fix-review']
    assert LEARNING_CONTEXT_TOPICS['safe-fix-review']==a['topic_id']
    for text in ('A Tag row groups all proposed areas','does not delete the known Tag','not a **Saved** acknowledgement','Verified recovery','Save Note','never replays'):
        assert text in a['body']


@pytest.mark.parametrize('theme',['light','dark'])
def test_safe_fix_help_f1_offline_find_return_preserves_exact_subset(review,library,theme,guided_source_font):
    from qt_app.theme import apply_theme
    o=review;d=o.d;apply_theme(o.scope.app,theme);set_check(d,0,Qt.Unchecked)
    before=checks(d);report=d.report;group=theme+'-safe-fix-guide';capture(d,group,'01_subset')
    d.tree.setFocus();QTest.keyClick(d.tree,Qt.Key_F1);wait_for(lambda:d.help_button._help_dialog is not None)
    guide=d.help_button._help_dialog;scroll(guide.guide,guide,group,'02_help')
    guide.close();guide,lib=read(d,library)
    assert lib._context=='safe-fix-review' and lib._current.topic.topic_id=='learning:safe-fix-review'
    r=lib._reader;scroll(r.guide,r,group,'03_offline')
    QTest.keyClick(r.guide,Qt.Key_F,Qt.ControlModifier);QTest.keyClicks(r.find_text,'Verified recovery');QTest.keyClick(r.find_text,Qt.Key_Return)
    assert r.guide.textCursor().hasSelection();capture(r,group,'04_find')
    QTest.mouseClick(next(b for b in r.findChildren(QPushButton) if 'Return' in b.text()),Qt.LeftButton)
    lib.close();guide.close();o.scope.settle(2)
    assert checks(d)==before and d.report is report and not o.finished
    assert d.selected_tag_ids()=={'synthetic-b'};capture(d,group,'05_return')


def test_safe_fix_mouse_help_does_not_change_subset_or_request_result(review,library):
    o=review;before=checks(o.d);guide,lib=read(o.d,library)
    assert lib._current.topic.topic_id=='learning:safe-fix-review' and checks(o.d)==before and not o.finished
    lib._reader.close();lib.close();guide.close();assert checks(o.d)==before and not o.finished


@pytest.mark.parametrize('failed_save',[False,True])
def test_exact_guide_notes_hold_selection_and_apply_until_explicit_retry(review,library,monkeypatch,failed_save):
    o=review;d=o.d;guide,lib=read(d,library)
    assert lib._current.topic.topic_id=='learning:safe-fix-review'
    lib._reader.close();QTest.mouseClick(lib.notes_button,Qt.LeftButton)
    QTest.keyClicks(lib.note,'Synthetic independent safe-fix guide note')
    saved=library[0].save_note;monkeypatch.setattr(QMessageBox,'warning',lambda *a,**kw:QMessageBox.Cancel)
    if failed_save:
        def fail(*a,**kw):raise OSError('Synthetic note save unavailable')
        monkeypatch.setattr(library[0],'save_note',fail);QTest.mouseClick(lib.save_note_button,Qt.LeftButton);wait_for(lambda:lib._task is None)
    before=checks(d);set_check(d,0,Qt.Unchecked);d.accept()
    assert checks(d)==before and lib._note_dirty() and not o.finished
    monkeypatch.setattr(library[0],'save_note',saved);QTest.mouseClick(lib.save_note_button,Qt.LeftButton)
    wait_for(lambda:lib._task is None and not lib._note_dirty());lib.close();guide.close();o.scope.settle(2)
    assert checks(d)==before and not o.finished
    set_check(d,0,Qt.Unchecked);assert d.selected_tag_ids()=={'synthetic-b'}


@pytest.mark.parametrize('theme',['light','dark'])
def test_safe_fix_header_ordinary_refused_empty_stale_source_states(review,theme,guided_source_font):
    from qt_app.theme import apply_theme
    o=review;d=o.d;apply_theme(o.scope.app,theme);group=theme+'-safe-fix-state'
    capture(d,group,'01_exact_review')
    r=Reading(d,'collectigenLearningLibraryOwner');set_check(d,0,Qt.Unchecked)
    assert d.selected_tag_ids()=={'synthetic-a','synthetic-b'};capture(d,group,'02_refused_subset')
    r.refuse=False;r.close()
    for i in range(3):set_check(d,i,Qt.Unchecked)
    assert not d.apply_button.isEnabled();capture(d,group,'03_empty_subset')
    o.report.changes[0].detail='Synthetic changed proposal';set_check(d,0,Qt.Checked)
    assert not d.apply_button.isEnabled();capture(d,group,'04_stale_report')
