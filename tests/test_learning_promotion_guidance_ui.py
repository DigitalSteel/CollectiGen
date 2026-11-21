"""Exact future-defaults guide with intercepted promotion/exclusion effects only."""
from pathlib import Path
import json
import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QPushButton,QMessageBox

from test_learning_promotion_review_ui import promotion,checks,set_check
from test_learning_setup_export_review_ui import Reading,read,scroll
from test_learning_focused_help_ui import library,wait_for,capture
from test_learning_guided_review_completion_ui import guided_source_font


def test_exact_future_defaults_guide_body_context_and_authority():
    from qt_app.help_content import SECTION_HELP
    from qt_app.learning_help_search import LEARNING_CONTEXT_TOPICS
    cohort=json.loads(Path('resources/learning/bundled_topics.json').read_bytes())
    article=next(x for x in cohort['topics'] if x['topic_id']=='learning:future-defaults-review')
    assert article['body']==SECTION_HELP['future-defaults-review']
    assert LEARNING_CONTEXT_TOPICS['future-defaults-review']==article['topic_id']
    for text in ('does not publish a release','selected settings overlaid','hidden checked rows',
                 'local reusable Tag, Character or Outfit','exclusion ledger has its own write',
                 'never replays Apply or Exclude','not proof that nothing changed','Save Note'):
        assert text in article['body']


@pytest.mark.parametrize('theme',['light','dark'])
def test_original_review_f1_full_help_offline_find_return(promotion,library,theme,guided_source_font):
    from qt_app.theme import apply_theme
    o=promotion;d=o.d;apply_theme(o.scope.app,theme);set_check(d,0,Qt.Unchecked)
    before=checks(d);group=theme+'-future-defaults-guide';capture(d,group,'01_subset')
    d.tree.setFocus();QTest.keyClick(d.tree,Qt.Key_F1);wait_for(lambda:d.help_button._help_dialog is not None)
    guide=d.help_button._help_dialog;scroll(guide.guide,guide,group,'02_help');guide.close()
    guide,lib=read(d,library)
    assert lib._context=='future-defaults-review' and lib._current.topic.topic_id=='learning:future-defaults-review'
    reader=lib._reader;scroll(reader.guide,reader,group,'03_offline')
    QTest.keyClick(reader.guide,Qt.Key_F,Qt.ControlModifier);QTest.keyClicks(reader.find_text,'exclusion ledger');QTest.keyClick(reader.find_text,Qt.Key_Return)
    assert reader.guide.textCursor().hasSelection();capture(reader,group,'04_find')
    QTest.mouseClick(next(b for b in reader.findChildren(QPushButton) if 'Return' in b.text()),Qt.LeftButton)
    lib.close();guide.close();o.scope.settle(2)
    assert checks(d)==before and not o.calls and not o.questions and not o.finished;capture(d,group,'05_return')


@pytest.mark.parametrize('theme',['light','dark'])
def test_selected_field_mode_uses_same_exact_context_and_keeps_overlay_scope(promotion,library,theme,guided_source_font):
    from qt_app.theme import apply_theme
    o=promotion.make(selected=True);d=o.d;apply_theme(o.scope.app,theme);group=theme+'-selected-defaults-guide'
    before=checks(d);capture(d,group,'01_selected_scope');guide,lib=read(d,library)
    assert lib._context=='future-defaults-review' and lib._current.topic.topic_id=='learning:future-defaults-review'
    assert 'selected settings overlaid' in lib._current.topic.body
    lib._reader.close();lib.close();guide.close();o.scope.settle(2)
    assert checks(d)==before and not d.exclude_button.isVisible() and not o.calls and not o.finished
    capture(d,group,'02_return')


@pytest.mark.parametrize('failed_save',[False,True])
def test_exact_guide_note_refusal_blocks_choices_and_effects_until_deliberate_retry(promotion,library,monkeypatch,failed_save):
    o=promotion;d=o.d;guide,lib=read(d,library)
    assert lib._current.topic.topic_id=='learning:future-defaults-review'
    lib._reader.close();QTest.mouseClick(lib.notes_button,Qt.LeftButton);QTest.keyClicks(lib.note,'Synthetic future-defaults review note')
    saved=library[0].save_note;monkeypatch.setattr(QMessageBox,'warning',lambda *a,**kw:QMessageBox.Cancel)
    if failed_save:
        def fail(*a,**kw):raise OSError('Synthetic independent note save unavailable')
        monkeypatch.setattr(library[0],'save_note',fail);QTest.mouseClick(lib.save_note_button,Qt.LeftButton);wait_for(lambda:lib._task is None)
    before=checks(d);set_check(d,0,Qt.Unchecked);d.apply();d.record_exclusions()
    assert checks(d)==before and lib._note_dirty() and not o.calls and not o.questions and not o.finished
    monkeypatch.setattr(library[0],'save_note',saved);QTest.mouseClick(lib.save_note_button,Qt.LeftButton)
    wait_for(lambda:lib._task is None and not lib._note_dirty());lib.close();guide.close();o.scope.settle(2)
    assert checks(d)==before and not o.calls and not o.finished
    set_check(d,0,Qt.Unchecked);QTest.mouseClick(d.apply_button,Qt.LeftButton)
    assert o.calls==[('apply',('synthetic-2',))] and len(o.finished)==1


@pytest.mark.parametrize('theme',['light','dark'])
def test_changed_help_header_preserves_refusal_empty_stale_and_completed_feedback(promotion,theme,guided_source_font,monkeypatch):
    from qt_app.theme import apply_theme
    o=promotion;d=o.d;apply_theme(o.scope.app,theme);group=theme+'-future-defaults-header'
    capture(d,group,'01_review');r=Reading(d,'collectigenLearningLibraryOwner');d.set_all(False)
    assert checks(d)==(Qt.Checked,Qt.Unchecked,Qt.Checked);capture(d,group,'02_reading_refusal')
    r.refuse=False;r.close();d.set_all(False);capture(d,group,'03_empty')
    d.check_recommended();o.candidates[0].payload['setting']='changed';d.apply();capture(d,group,'04_stale')
    known=promotion.make(selected=True);readers=[]
    monkeypatch.setattr(known.module.QMessageBox,'information',lambda *a,**kw:readers.append(Reading(known.d,'collectigenLearningLibraryOwner')))
    QTest.mouseClick(known.d.apply_button,Qt.LeftButton);readers[0].refuse=False;readers[0].close()
    assert 'Applied 2 reusable' in known.d.validation.text() and 'Backup:' in known.d.validation.text()
    capture(known.d,group,'05_known_receipt')
