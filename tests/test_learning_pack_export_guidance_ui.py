"""Exact complete-Pack export guidance;no source inspection or Pack creation."""
from pathlib import Path
import copy,json
import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QPushButton,QMessageBox
from test_learning_pack_export_review_ui import export_review
from test_learning_setup_export_review_ui import Reading,read,scroll
from test_learning_focused_help_ui import library,wait_for,capture
from test_learning_guided_review_completion_ui import guided_source_font


def test_exact_pack_export_body_context_and_authority():
    from qt_app.help_content import SECTION_HELP
    from qt_app.learning_help_search import LEARNING_CONTEXT_TOPICS
    cohort=json.loads(Path('resources/learning/bundled_topics.json').read_bytes())
    article=next(x for x in cohort['topics'] if x['topic_id']=='learning:knowledge-pack-export-review')
    assert article['body']==SECTION_HELP['knowledge-pack-export-review']
    assert LEARNING_CONTEXT_TOPICS['knowledge-pack-export-review']==article['topic_id']
    for text in ('does not limit the exported records','not a privacy check','not an **Export complete** acknowledgement',
                 'does not upload or send it','Closing a reader never replays export approval','empty or blocked plan','Save Note'):
        assert text in article['body']


@pytest.mark.parametrize('theme',['light','dark'])
def test_complete_paged_review_f1_help_offline_find_return(export_review,library,theme,guided_source_font):
    from qt_app.theme import apply_theme
    o=export_review.make(large=True);d=o.d;apply_theme(o.scope.app,theme);group=theme+'-pack-export-guide'
    QTest.mouseClick(d.load_more,Qt.LeftButton);assert d.model.loaded_count==206
    index=d.model.index(1,0);QTest.mouseClick(d.table.viewport(),Qt.LeftButton,pos=d.table.visualRect(index).center())
    before=d.selected_details.toPlainText();capture(d,group,'01_complete_paged_scope')
    d.table.setFocus();QTest.keyClick(d.table,Qt.Key_F1);wait_for(lambda:d.help_button._help_dialog is not None)
    guide=d.help_button._help_dialog;scroll(guide.guide,guide,group,'02_help');guide.close()
    guide,lib=read(d,library);assert lib._context=='knowledge-pack-export-review' and lib._current.topic.topic_id=='learning:knowledge-pack-export-review'
    reader=lib._reader;scroll(reader.guide,reader,group,'03_offline')
    QTest.keyClick(reader.guide,Qt.Key_F,Qt.ControlModifier);QTest.keyClicks(reader.find_text,'privacy check');QTest.keyClick(reader.find_text,Qt.Key_Return)
    assert reader.guide.textCursor().hasSelection();capture(reader,group,'04_find')
    QTest.mouseClick(next(b for b in reader.findChildren(QPushButton) if 'Return' in b.text()),Qt.LeftButton)
    lib.close();guide.close();o.scope.settle(2)
    assert d.plan is o.plan and d.model.total_count==206 and d.model.loaded_count==206 and d.selected_details.toPlainText()==before and not o.finished
    capture(d,group,'05_return');QTest.mouseClick(d.export_button,Qt.LeftButton)
    assert o.finished==[1] and o.plan.summary_dict()=={'tags':205}


@pytest.mark.parametrize('failed_save',[False,True])
def test_exact_guide_note_refusal_prevents_approval_without_replay(export_review,library,monkeypatch,failed_save):
    o=export_review;d=o.d;guide,lib=read(d,library);assert lib._current.topic.topic_id=='learning:knowledge-pack-export-review'
    lib._reader.close();QTest.mouseClick(lib.notes_button,Qt.LeftButton);QTest.keyClicks(lib.note,'Synthetic complete-Pack review note')
    saved=library[0].save_note;monkeypatch.setattr(QMessageBox,'warning',lambda *a,**kw:QMessageBox.Cancel)
    if failed_save:
        def fail(*a,**kw):raise OSError('Synthetic note save unavailable')
        monkeypatch.setattr(library[0],'save_note',fail);QTest.mouseClick(lib.save_note_button,Qt.LeftButton);wait_for(lambda:lib._task is None)
    QTest.mouseClick(d.export_button,Qt.LeftButton);assert lib._note_dirty() and not o.finished and d.plan is o.plan
    monkeypatch.setattr(library[0],'save_note',saved);QTest.mouseClick(lib.save_note_button,Qt.LeftButton)
    wait_for(lambda:lib._task is None and not lib._note_dirty());lib.close();guide.close();o.scope.settle(2);assert not o.finished
    QTest.mouseClick(d.export_button,Qt.LeftButton);assert o.finished==[1]


@pytest.mark.parametrize('theme',['light','dark'])
def test_changed_header_empty_stale_and_refused_states(export_review,theme,guided_source_font):
    from qt_app.theme import apply_theme
    o=export_review;apply_theme(o.scope.app,theme);group=theme+'-pack-export-header';capture(o.d,group,'01_review')
    r=Reading(o.d,'collectigenLearningLibraryOwner');o.d.accept();assert not o.finished
    capture(o.d,group,'02_reading_refusal');r.refuse=False;r.close()
    empty=o.make(empty=True);empty.d.accept();capture(empty.d,group,'03_empty')
    stale=o.make(large=True);stale.d.plan=copy.deepcopy(stale.d.plan);stale.d.accept();QTest.mouseClick(stale.d.load_more,Qt.LeftButton)
    assert not stale.finished and 'Review changed' in stale.d.result_status.text();capture(stale.d,group,'04_stale_paged')
