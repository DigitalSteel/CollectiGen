"""Exact cache guidance and source hierarchy; cache producers never execute."""
import hashlib
import json
from pathlib import Path
from types import SimpleNamespace as NS

import pytest
from PySide6.QtCore import QPoint,Qt
from PySide6.QtTest import QTest

from test_learning_model_cache_completion_ui import cache
from test_learning_model_cache_choices_ui import populate
from test_learning_focused_help_ui import library,wait_for,capture
from test_learning_setup_export_review_ui import read
from test_learning_guided_review_completion_ui import guided_source_font


def test_cache_guide_exact_body_and_preserved_topic_cohort():
    from qt_app.help_content import SECTION_HELP
    from qt_app.learning_help_search import LEARNING_CONTEXT_TOPICS
    content=json.loads(Path('resources/learning/bundled_topics.json').read_bytes())
    old=json.loads(Path('docs/patches/LRN-01G91B-reviewed-identity.json').read_bytes())
    identity=json.loads(Path('docs/patches/LRN-01G92B3-reviewed-identity.json').read_bytes())
    prior=content['topics'][:old['topic_count']]
    assert hashlib.sha256(json.dumps(prior,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()).hexdigest()==identity['previous_topic_objects_sha256']
    assert {k:LEARNING_CONTEXT_TOPICS[k] for k in old['context_topics']}==old['context_topics']
    topic=next(t for t in content['topics'] if t['topic_id']=='learning:model-cache')
    assert topic['topic_id']=='learning:model-cache' and topic['body']==SECTION_HELP['model-cache']
    assert LEARNING_CONTEXT_TOPICS['model-cache']==topic['topic_id']
    for text in ('Archive','Fast','execution lease','Prepare Reviewed Copies','Review Pin Release',
                 'Review Checked Cleanup','Resume Reviewed Operation','never retargets recovery',
                 'stop request is not an undo','closing a reader never replays','remain separately unqualified'):
        assert text in topic['body']


@pytest.mark.parametrize('theme',['light','dark'])
def test_visible_cache_tabs_help_f1_and_offline_guide(cache,library,theme,guided_source_font):
    from qt_app.theme import apply_theme
    o=cache;d=o.d;c=populate(o);apply_theme(o.scope.app,theme);group=theme+'-cache-guidance'
    d.resize(1080,800);o.scope.settle(2)
    for index in range(5):
        QTest.mouseClick(d.tabs.tabBar(),Qt.LeftButton,pos=d.tabs.tabBar().tabRect(index).center())
        assert d.tabs.currentIndex()==index
        if index==3:
            QTest.mouseClick(d.customize_cleanup,Qt.LeftButton,pos=QPoint(8,d.customize_cleanup.height()//2))
            assert d.cleanup_advanced.isVisible()
            assert d.entries.horizontalScrollBar().maximum()==0
            for column in (2,3):
                x=d.entries.columnViewportPosition(column)
                assert x>=0 and x+d.entries.columnWidth(column)<=d.entries.viewport().width()
            for column in range(4):assert c.entry.toolTip(column)==c.entry.text(column)
        capture(d,group,f'0{index+1}_tab')
    guide,lib=read(d,library)
    assert lib._context=='model-cache' and lib._current.topic.topic_id=='learning:model-cache'
    reader=lib._reader;capture(reader,group,'06_guide')
    reader.guide.setFocus();QTest.keyClick(reader.guide,Qt.Key_F,Qt.ControlModifier)
    QTest.keyClicks(reader.find_text,'stop request is not an undo');QTest.keyClick(reader.find_text,Qt.Key_Return)
    assert reader.guide.textCursor().hasSelection();capture(reader,group,'07_find_stop')
    reader.close();lib.close();guide.close();o.scope.settle(2)
    d.activateWindow();d.help_button.setFocus();wait_for(d.help_button.hasFocus)
    QTest.keyClick(d.help_button,Qt.Key_F1)
    wait_for(lambda:d.help_button._help_dialog is not None and d.help_button._help_dialog.isVisible())
    d.help_button._help_dialog.close()
    assert not o.calls and c.source.currentIndex()==1 and c.item.checkState(0)==Qt.Checked


def test_cache_note_failed_save_holds_reload_until_explicit_retry(cache,library,monkeypatch):
    from PySide6.QtWidgets import QMessageBox
    o=cache;d=o.d;c=populate(o);proposal=NS(operation_id='synthetic-recovery');d._recovery=proposal
    guide,lib=read(d,library);lib._reader.close()
    QTest.mouseClick(lib.notes_button,Qt.LeftButton);QTest.keyClicks(lib.note,'Synthetic cache decision note')
    monkeypatch.setattr(QMessageBox,'warning',lambda *a,**k:QMessageBox.Cancel)
    QTest.mouseClick(d.reload,Qt.LeftButton)
    assert d._recovery is proposal and lib._note_dirty() and not o.calls
    save=library[0].save_note
    def fail(*a,**k):raise OSError('Synthetic note save refused')
    monkeypatch.setattr(library[0],'save_note',fail);QTest.mouseClick(lib.save_note_button,Qt.LeftButton)
    wait_for(lambda:lib._task is None)
    QTest.mouseClick(d.reload,Qt.LeftButton);assert d._recovery is proposal and not o.calls
    monkeypatch.setattr(library[0],'save_note',save);QTest.mouseClick(lib.save_note_button,Qt.LeftButton)
    wait_for(lambda:lib._task is None and not lib._note_dirty());lib.close();guide.close();o.scope.settle(2)
    assert d._recovery is proposal and not o.calls
    QTest.mouseClick(d.reload,Qt.LeftButton)
    assert o.calls==['Reading recorded cache state'] and d._recovery is None
