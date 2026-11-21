"""Goal-led checkpoint guidance over original controls and intercepted producers."""
import hashlib
import json
from pathlib import Path

import pytest
from PySide6.QtCore import QPoint,Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QFileDialog

from test_learning_checkpoint_export_outcomes_ui import checkpoint,returned,terminal
from test_learning_checkpoint_export_completion_ui import owner
from test_learning_focused_help_ui import library,wait_for,capture
from test_learning_setup_export_review_ui import read
from test_learning_guided_review_completion_ui import guided_source_font


def check_primary(d,expected):
    buttons=(d.export_button,d.review_button,d.register_button,d.generate_button)
    assert [b for b in buttons if b.property('primary')]==([expected] if expected else [])


def complete_last(o):
    t=o.tasks[-1];terminal(t,'complete',returned(t))


def export_and_register(o):
    d=o.d;QTest.mouseClick(d.export_button,Qt.LeftButton);complete_last(o)
    QTest.mouseClick(d.review_button,Qt.LeftButton);complete_last(o)
    QTest.mouseClick(d.register_button,Qt.LeftButton);complete_last(o)


def test_exact_checkpoint_guide_and_previous_cohort_preserved():
    from qt_app.help_content import SECTION_HELP
    from qt_app.learning_help_search import LEARNING_CONTEXT_TOPICS
    c=json.loads(Path('resources/learning/bundled_topics.json').read_bytes())
    old=json.loads(Path('docs/patches/LRN-01G92B3-reviewed-identity.json').read_bytes())
    identity=json.loads(Path('docs/patches/LRN-01G93B2-reviewed-identity.json').read_bytes())
    assert hashlib.sha256(json.dumps(c['topics'][:old['topic_count']],sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()).hexdigest()==identity['previous_topic_objects_sha256']
    assert {k:LEARNING_CONTEXT_TOPICS[k] for k in old['context_topics']}==old['context_topics']
    t=next(t for t in c['topics'] if t['topic_id']=='learning:training-checkpoint-export')
    assert t['body']==SECTION_HELP['training-checkpoint-export'] and LEARNING_CONTEXT_TOPICS['training-checkpoint-export']==t['topic_id']
    for text in ('FP32','not a quality grade','separate file and receipt','Review Model Registration',
                 'Show optional comparison','Save Note','stop request is not an undo',
                 'closing a reader never replays','remain separately unqualified'):
        assert text.casefold() in t['body'].casefold()


@pytest.mark.parametrize('theme',['light','dark'])
def test_visible_checkpoint_steps_optional_controls_and_exact_guide(owner,library,theme,monkeypatch,guided_source_font):
    from qt_app.theme import apply_theme
    o=owner;d=o.d;apply_theme(o.scope.app,theme);d.resize(1000,800);o.scope.settle(2);group=theme+'-checkpoint-guidance'
    assert d.help_button.isVisible() and not d.optional_actions.isVisible()
    check_primary(d,d.export_button);capture(d,group,'01_export')
    QTest.mouseClick(d.export_button,Qt.LeftButton);assert len(o.tasks)==1;complete_last(o)
    assert d.export is o.value;check_primary(d,d.review_button);capture(d,group,'02_exported')
    QTest.mouseClick(d.review_button,Qt.LeftButton);complete_last(o)
    assert d.revision=='a'*64;check_primary(d,d.register_button);capture(d,group,'03_registration_reviewed')
    QTest.mouseClick(d.register_button,Qt.LeftButton);complete_last(o)
    assert o.registered==[d.resource_id];check_primary(d,d.generate_button);capture(d,group,'04_registered')
    QTest.mouseClick(d.optional_toggle,Qt.LeftButton,pos=QPoint(8,d.optional_toggle.height()//2))
    assert d.optional_actions.isVisible() and d.evaluation_button.isEnabled() and d.validation_button.isEnabled()
    assert len(o.calls)==2 and not o.routes;capture(d,group,'05_optional')
    def choose(*a,**k):d.previous['step']=99;return str(o.value.path),''
    monkeypatch.setattr(QFileDialog,'getSaveFileName',choose);QTest.mouseClick(d.export_button,Qt.LeftButton)
    assert d._checkpoint_source_held and d.export is o.value and len(o.tasks)==3
    assert 'source changed' in d.registration_step.text() and 'Use it in Generate' not in d.registration_step.text()
    check_primary(d,None);capture(d,group,'06_source_held')
    guide,lib=read(d,library)
    assert lib._context=='training-checkpoint-export' and lib._current.topic.topic_id=='learning:training-checkpoint-export'
    reader=lib._reader;capture(reader,group,'07_guide')
    reader.guide.setFocus();QTest.keyClick(reader.guide,Qt.Key_F,Qt.ControlModifier)
    QTest.keyClicks(reader.find_text,'stop request is not an undo');QTest.keyClick(reader.find_text,Qt.Key_Return)
    assert reader.guide.textCursor().hasSelection();capture(reader,group,'08_guide_find')
    reader.close();lib.close();guide.close();o.scope.settle(2)
    d.activateWindow();d.help_button.setFocus();wait_for(d.help_button.hasFocus)
    QTest.keyClick(d.help_button,Qt.Key_F1)
    wait_for(lambda:d.help_button._help_dialog is not None and d.help_button._help_dialog.isVisible())
    d.help_button._help_dialog.close();assert not o.routes and len(o.tasks)==3


def test_exact_note_save_refusal_keeps_registration_review_until_retry(owner,library,monkeypatch):
    from PySide6.QtWidgets import QMessageBox
    o=owner;d=o.d;d.export=o.value;d._update();guide,lib=read(d,library);lib._reader.close()
    QTest.mouseClick(lib.notes_button,Qt.LeftButton);QTest.keyClicks(lib.note,'Synthetic checkpoint evaluation note')
    monkeypatch.setattr(QMessageBox,'warning',lambda *a,**k:QMessageBox.Cancel)
    QTest.mouseClick(d.review_button,Qt.LeftButton);assert lib._note_dirty() and not o.tasks and d.export is o.value
    save=library[0].save_note
    def fail(*a,**k):raise OSError('Synthetic checkpoint note save failed')
    monkeypatch.setattr(library[0],'save_note',fail);QTest.mouseClick(lib.save_note_button,Qt.LeftButton)
    wait_for(lambda:lib._task is None)
    QTest.mouseClick(d.review_button,Qt.LeftButton);assert not o.tasks and d.export is o.value
    monkeypatch.setattr(library[0],'save_note',save);QTest.mouseClick(lib.save_note_button,Qt.LeftButton)
    wait_for(lambda:lib._task is None and not lib._note_dirty());lib.close();guide.close();o.scope.settle(2)
    assert not o.tasks and d.export is o.value
    QTest.mouseClick(d.review_button,Qt.LeftButton);assert len(o.tasks)==1


def test_visible_generate_route_preserves_opened_confirmation(owner):
    o=owner;export_and_register(o)
    o.d.generationRequested.connect(lambda resource:o.d.accept())
    QTest.mouseClick(o.d.generate_button,Qt.LeftButton)
    assert len(o.routes)==1 and o.routes[0][0]=='generate' and o.results==[1]
    assert len(o.calls)==2 and len(o.registered)==1
