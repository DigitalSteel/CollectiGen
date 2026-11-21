"""Exact Image Knowledge guide and isolated reading;no history operations."""
from pathlib import Path
import hashlib,json
import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QPushButton,QMessageBox
from qt_app.help_content import section_help,IMAGE_KNOWLEDGE_HISTORY_HELP
from qt_app.learning_help_search import LEARNING_CONTEXT_TOPICS
from test_learning_history_completion_ui import actor
from test_learning_history_intent_ui import ready,snapshot
from test_learning_focused_help_ui import library,capture,wait_for
from test_learning_setup_export_review_ui import read,scroll

TOPIC='learning:image-knowledge-history'
CONTEXT='image-knowledge-history'


def test_exact_history_guide_body_context_and_authority():
    corpus=json.loads(Path('resources/learning/bundled_topics.json').read_bytes())
    article=next(t for t in corpus['topics'] if t['topic_id']==TOPIC)
    assert article['body']==section_help(CONTEXT)==IMAGE_KNOWLEDGE_HISTORY_HELP
    assert article['contexts']==[CONTEXT] and LEARNING_CONTEXT_TOPICS[CONTEXT]==TOPIC
    assert article['kind']=='decision-guide' and article['review_state']=='reviewed-source'
    for term in ['one target per image','partial page','Update Selected History List','Recorded absence',
        'Required related tag state','Review Proposed Changes','Each image is a separate transaction',
        'Show exact saved data','previous TXT bytes','independent reading note','not immediate Undo']:
        assert term in article['body'],term


def test_prior_topic_objects_and_retained_snapshots_remain_exact():
    current=json.loads(Path('docs/patches/LRN-01G75C1-reviewed-identity.json').read_bytes())
    corpus=json.loads(Path('resources/learning/bundled_topics.json').read_bytes())
    prior=current['previous_snapshot'];raw=Path(prior['path']).read_bytes();old=json.loads(raw)
    assert hashlib.sha256(raw).hexdigest()==prior['sha256']
    historical=old['historical_snapshot']
    assert hashlib.sha256(Path(historical['path']).read_bytes()).hexdigest()==historical['sha256']
    prefix=corpus['topics'][:old['topic_count']]
    assert hashlib.sha256(json.dumps(prefix,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()).hexdigest()==current['previous_topic_objects_sha256']
    assert [t['topic_id'] for t in corpus['topics'][old['topic_count']:current['topic_count']]]==[TOPIC]


@pytest.mark.parametrize('kind',['versions','embedded'])
@pytest.mark.parametrize('theme',['light','dark'])
def test_original_history_help_f1_offline_find_and_return(qt_test_scope,monkeypatch,library,kind,theme):
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app,theme)
    with actor(qt_test_scope,monkeypatch,kind) as o:
        d=o.d if kind=='versions' else o.d.active_panel
        qt_test_scope.show(o.d,size=(1800,1000));group=theme+'-'+kind+'-history-guide'
        before=snapshot(d)
        assert d.help_button.isVisible()
        capture(o.d,group,'01_header_help')
        o.d.activateWindow();d.units.setFocus();wait_for(d.units.hasFocus)
        QTest.keyClick(d.units,Qt.Key_F1)
        wait_for(lambda:d.help_button._help_dialog is not None)
        guide=d.help_button._help_dialog
        assert guide.windowTitle()=='Image Knowledge History & Versions Help'
        scroll(guide.guide,guide,group,'02_help_article');guide.close()
        guide,lib=read(d,library)
        assert lib._context==CONTEXT and lib._current.topic.topic_id==TOPIC
        r=lib._reader;scroll(r.guide,r,group,'03_offline_article')
        QTest.keyClick(r.guide,Qt.Key_F,Qt.ControlModifier)
        QTest.keyClicks(r.find_text,'previous TXT bytes');QTest.keyClick(r.find_text,Qt.Key_Return)
        assert r.guide.textCursor().hasSelection()
        capture(r,group,'04_find_exact_recovery_boundary')
        QTest.mouseClick(next(b for b in r.findChildren(QPushButton) if 'Return' in b.text()),Qt.LeftButton)
        assert not r.isVisible();capture(lib,group,'05_return_to_library')
        lib.close();guide.close()
        assert snapshot(d)==before and not o.results and not o.calls and d._task is None
        capture(o.d,group,'06_history_preserved')


@pytest.mark.parametrize('theme',['light','dark'])
def test_actual_isolated_reading_note_holds_restore_until_retry(qt_test_scope,monkeypatch,library,theme):
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app,theme)
    with ready(qt_test_scope,monkeypatch) as o:
        qt_test_scope.show(o.host,size=(1800,1000));group=theme+'-history-note'
        before=snapshot(o.d)
        guide,lib=read(o.d,library);lib._reader.close()
        QTest.mouseClick(lib.notes_button,Qt.LeftButton);QTest.keyClicks(lib.note,'Synthetic exact history reading note')
        monkeypatch.setattr(QMessageBox,'warning',lambda *a,**kw:QMessageBox.Cancel)
        o.d.apply_button.click()
        assert snapshot(o.d)==before and not o.calls and lib.isVisible() and lib._note_dirty()
        capture(lib,group,'01_note_holds_restore')
        QTest.mouseClick(lib.save_note_button,Qt.LeftButton)
        wait_for(lambda:lib._task is None and not lib._note_dirty())
        assert library[0].note(TOPIC)=='Synthetic exact history reading note'
        qt_test_scope.settle();assert not o.calls and snapshot(o.d)==before
        lib.close();guide.close();capture(o.host,group,'02_deliberate_retry_ready')
        o.d.apply_button.click()
        assert len(o.calls)==1 and o.calls[0][1][0]=='restore'
        # Captured request only:never invoke its actual browser operation.


def test_failed_isolated_note_keeps_original_restore_draft(qt_test_scope,monkeypatch,library):
    with ready(qt_test_scope,monkeypatch) as o:
        before=snapshot(o.d);guide,lib=read(o.d,library);lib._reader.close()
        QTest.mouseClick(lib.notes_button,Qt.LeftButton);QTest.keyClicks(lib.note,'Synthetic note failure retained')
        original=library[0].save_note
        def unavailable(*a,**kw):raise OSError('Synthetic note storage unavailable')
        monkeypatch.setattr(library[0],'save_note',unavailable)
        monkeypatch.setattr(QMessageBox,'warning',lambda *a,**kw:QMessageBox.Cancel)
        QTest.mouseClick(lib.save_note_button,Qt.LeftButton);wait_for(lambda:lib._task is None)
        o.d.apply_button.click()
        assert not o.calls and snapshot(o.d)==before and lib._note_dirty()
        monkeypatch.setattr(library[0],'save_note',original)
        QTest.mouseClick(lib.save_note_button,Qt.LeftButton);wait_for(lambda:lib._task is None and not lib._note_dirty())
        lib.close();guide.close();assert not o.calls
        o.d.apply_button.click();assert len(o.calls)==1
