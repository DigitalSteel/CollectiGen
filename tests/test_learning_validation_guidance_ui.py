"""Exact validation guide and connected synthetic controls;no evaluator I/O."""
import hashlib,json
from pathlib import Path

import pytest
from PySide6.QtCore import QPoint,Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QMessageBox

from test_learning_validation_preparation_ui import validation,returned,terminal,capture,guided_source_font
from test_learning_validation_returns_ui import outcome
from test_learning_focused_help_ui import library,wait_for
from test_learning_setup_export_review_ui import read,scroll


def primary(d,wanted):
    assert [b for b in (d.check_button,d.prepare_button,d.start_button,d.recover_button)
        if b.property('primary')]==([wanted] if wanted else [])


def complete(o):
    t=o.tasks[-1];value=returned(t);terminal(t,'complete',value);return value


def test_validation_guide_is_exact_and_prior_topics_and_contexts_are_preserved():
    from qt_app.help_content import SECTION_HELP
    from qt_app.learning_help_search import LEARNING_CONTEXT_TOPICS
    data=json.loads(Path('resources/learning/bundled_topics.json').read_bytes())
    old=json.loads(Path('docs/patches/LRN-01G94B2-reviewed-identity.json').read_bytes())
    current=json.loads(Path('docs/patches/LRN-01G95B-reviewed-identity.json').read_bytes())
    assert hashlib.sha256(json.dumps(data['topics'][:108],sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()).hexdigest()==current['previous_topic_objects_sha256']
    assert {k:LEARNING_CONTEXT_TOPICS[k] for k in old['context_topics']}==old['context_topics']
    t=next(t for t in data['topics'] if t['topic_id']=='learning:training-validation')
    assert t['topic_id']=='learning:training-validation' and t['body']==SECTION_HELP['training-validation']
    assert LEARNING_CONTEXT_TOPICS['training-validation']==t['topic_id']
    for text in ('not an image-quality score','250 and 750','Save Note','Save, Discard or Cancel',
        'stop request is not an undo','Closing a reader never replays','cannot authorize product evaluation',
        'qualification','separately from training'):
        assert text.casefold() in t['body'].casefold()


@pytest.mark.parametrize('theme',['light','dark'])
def test_visible_validation_steps_recovery_exact_guide_and_f1(validation,library,theme,monkeypatch,guided_source_font):
    from qt_app.theme import apply_theme
    o=validation;d=o.d;apply_theme(o.scope.app,theme);d.resize(1000,820)
    group=theme+'-validation-guidance';d._request=None;d._phase='new';d._update()
    assert d.help_button.isVisible() and not d.expert_tools.isVisible();primary(d,d.check_button)
    capture(d,group,'01_check_readiness')
    monkeypatch.setattr(d,'_source_request',lambda job:o.request)
    monkeypatch.setattr(o.module,'qualified_profile',lambda:{'synthetic':True})
    monkeypatch.setattr(o.module,'_qualification_matches_request',lambda *a:None)
    QTest.mouseClick(d.check_button,Qt.LeftButton);complete(o);primary(d,d.prepare_button)
    capture(d,group,'02_prepare_ready')
    QTest.mouseClick(d.prepare_button,Qt.LeftButton);complete(o);primary(d,d.start_button)
    assert not d.check_button.isEnabled() and len(o.published)==1 and not d._ever_started
    capture(d,group,'03_exact_prepared')
    r=outcome(o);monkeypatch.setattr(d.service,'execute',lambda *a,**kw:r)
    QTest.mouseClick(d.start_button,Qt.LeftButton);primary(d,None)
    assert d.cancel_button.isVisible() and not d.expert_tools.isVisible()
    capture(d,group,'04_owned_work');complete(o)
    assert d._report is r.report and not d.cancel_button.isVisible();primary(d,None)
    capture(d,group,'05_measurement_retained')
    QTest.mouseClick(d.expert_toggle,Qt.LeftButton,pos=QPoint(8,d.expert_toggle.height()//2))
    assert d.expert_tools.isVisible() and d.recover_button.isEnabled()
    monkeypatch.setattr(d.service,'recover',lambda p:r)
    QTest.mouseClick(d.recover_button,Qt.LeftButton);complete(o)
    assert len(o.published)==3 and not d._needs_validation_recovery()
    capture(d,group,'06_explicit_recovery')
    guide,lib=read(d,library)
    assert lib._context=='training-validation' and lib._current.topic.topic_id=='learning:training-validation'
    reader=lib._reader;scroll(reader.guide,reader,group,'07_full_guide')
    reader.guide.setFocus();QTest.keyClick(reader.guide,Qt.Key_F,Qt.ControlModifier)
    QTest.keyClicks(reader.find_text,'stop request is not an undo');QTest.keyClick(reader.find_text,Qt.Key_Return)
    assert reader.guide.textCursor().hasSelection();capture(reader,group,'08_guide_find')
    reader.close();lib.close();guide.close();o.scope.settle(2)
    d.activateWindow();d.help_button.setFocus();wait_for(d.help_button.hasFocus)
    QTest.keyClick(d.help_button,Qt.Key_F1)
    wait_for(lambda:d.help_button._help_dialog is not None and d.help_button._help_dialog.isVisible())
    d.help_button._help_dialog.close();assert len(o.tasks)==4 and len(o.published)==3


def test_independent_learning_note_refusal_failure_and_save_never_prepare(validation,library,monkeypatch):
    o=validation;guide,lib=read(o.d,library);lib._reader.close()
    QTest.mouseClick(lib.notes_button,Qt.LeftButton);QTest.keyClicks(lib.note,'Synthetic validation Learning Note')
    monkeypatch.setattr(QMessageBox,'warning',lambda *a,**kw:QMessageBox.Cancel)
    o.d.prepare_button.click();assert lib._note_dirty() and not o.tasks and not o.calls
    save=library[0].save_note
    def fail(*a,**kw):raise OSError('Synthetic Learning Note save failure')
    monkeypatch.setattr(library[0],'save_note',fail);QTest.mouseClick(lib.save_note_button,Qt.LeftButton)
    wait_for(lambda:lib._task is None);o.d.prepare_button.click()
    assert lib._note_dirty() and not o.tasks and not o.calls
    monkeypatch.setattr(library[0],'save_note',save);QTest.mouseClick(lib.save_note_button,Qt.LeftButton)
    wait_for(lambda:lib._task is None and not lib._note_dirty())
    lib.close();guide.close();o.scope.settle(2);assert not o.tasks
    o.d.prepare_button.click();complete(o)
    assert len(o.calls)==1 and not o.d._ever_started


def test_recovery_hold_automatically_exposes_recovery(validation):
    o=validation;o.d._prepared=o.prepared;o.d._ever_started=True;o.d._last_outcome_seen=False;o.d._update()
    assert o.d.expert_toggle.isChecked() and o.d.expert_tools.isVisible()
    primary(o.d,o.d.recover_button)
