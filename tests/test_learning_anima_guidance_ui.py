"""Exact Anima Help/Library guide and source-component progression; no native run."""
import hashlib,json
from pathlib import Path

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QMessageBox

from test_learning_anima_completion_ui import anima
from test_learning_anima_returns_ui import returned_anima, settle
from test_learning_focused_help_ui import library, wait_for, capture
from test_learning_setup_export_review_ui import read, scroll
from test_learning_guided_review_completion_ui import guided_source_font


def test_exact_anima_guide_preserves_previous_cohort():
    from qt_app.help_content import SECTION_HELP
    from qt_app.learning_help_search import LEARNING_CONTEXT_TOPICS
    data=json.loads(Path('resources/learning/bundled_topics.json').read_bytes())
    prior=json.loads(Path('docs/patches/LRN-01G95B-reviewed-identity.json').read_bytes())
    current=json.loads(Path('docs/patches/LRN-01G96B-reviewed-identity.json').read_bytes())
    # Full cohort preservation is checked by the current central shipped snapshot.
    assert {k:LEARNING_CONTEXT_TOPICS[k] for k in prior['context_topics']}==prior['context_topics']
    t=next(t for t in data['topics'] if t['topic_id']=='learning:training-anima');assert t['topic_id']=='learning:training-anima' and t['body']==SECTION_HELP['training-anima']
    assert LEARNING_CONTEXT_TOPICS['training-anima']==t['topic_id']
    for text in ('DiT-only','2,000','rank 4 or 8','eight-hour','Save, Discard or Cancel',
            'Closing a reader never replays','stop request is not an undo','does not release protection',
            'quality remains unmeasured','separate explicit GPU action','qualification','independently of Image Knowledge'):
        assert text.casefold() in t['body'].casefold()


def primary(d,wanted):
    buttons=(d.saved_button,d.open_trainer_setup_button,d.preview_button,d.open_button,
        d.prepare_button,d.start_button,d.stop_button,d.recover_button,d.review_return_button,
        d.verify_button,d.register_button,d.retry_resources_button,d.open_resources_button)
    assert [b for b in buttons if b.property('primary')]==([wanted] if wanted else [])


@pytest.mark.parametrize('theme',['light','dark'])
def test_visible_anima_progression_exact_help_f1_and_full_guide(returned_anima,library,theme,guided_source_font):
    from qt_app.theme import apply_theme
    o=returned_anima;d=o.d;apply_theme(o.scope.app,theme);d.resize(1100,900)
    group=theme+'-anima-guidance';primary(d,d.preview_button)
    capture(d,group,'01_check_readiness')
    d.preview_button.click();settle(o);primary(d,d.prepare_button)
    d.prepare_button.click();settle(o);primary(d,None)
    capture(d,group,'02_exact_prepared')
    d.sections.setCurrentIndex(1);d.fixed_settings_button.click()
    assert d.rank.isEnabled() and d.steps.isReadOnly()
    capture(d,group,'03_fixed_settings')
    d.acknowledge.setChecked(True);primary(d,d.start_button)
    d.start_button.click();primary(d,d.stop_button)
    capture(d,group,'04_owned_run');settle(o);primary(d,d.verify_button)
    d.verify_button.click();settle(o);primary(d,d.register_button)
    d.register_button.click();settle(o);primary(d,None)
    assert d._registered and len(o.registered)==1
    capture(d,group,'05_registered')
    guide,lib=read(d,library)
    assert lib._context=='training-anima' and lib._current.topic.topic_id=='learning:training-anima'
    scroll(lib._reader.guide,lib._reader,group,'06_full_guide')
    lib._reader.close();lib.close();guide.close();o.scope.settle(2)
    d.activateWindow();d.help_button.setFocus();wait_for(d.help_button.hasFocus)
    QTest.keyClick(d.help_button,Qt.Key_F1)
    wait_for(lambda:d.help_button._help_dialog is not None and d.help_button._help_dialog.isVisible())
    d.help_button._help_dialog.close();assert len(o.tasks)==5


def test_dirty_learning_note_and_failed_save_block_anima_intent(returned_anima,library,monkeypatch):
    o=returned_anima;guide,lib=read(o.d,library);lib._reader.close()
    lib.notes_button.click();QTest.keyClicks(lib.note,'Synthetic independent Anima Learning Note')
    monkeypatch.setattr(QMessageBox,'warning',lambda *a,**kw:QMessageBox.Cancel)
    o.d.preview_button.click();assert lib._note_dirty() and not o.tasks
    original=library[0].save_note
    def fail(*a,**kw):raise OSError('Synthetic note save failure')
    monkeypatch.setattr(library[0],'save_note',fail);lib.save_note_button.click()
    wait_for(lambda:lib._task is None);o.d.preview_button.click();assert lib._note_dirty() and not o.tasks
    monkeypatch.setattr(library[0],'save_note',original);lib.save_note_button.click()
    wait_for(lambda:lib._task is None and not lib._note_dirty());lib.close();guide.close();o.scope.settle(2)
    assert not o.tasks
    o.d.preview_button.click();settle(o);assert len(o.tasks)==1


@pytest.mark.parametrize('theme',['light','dark'])
def test_visible_setup_return_source_hold_and_exact_reopen(returned_anima,theme,guided_source_font):
    from qt_app.theme import apply_theme
    from test_training_anima_ui import setup
    o=returned_anima;d=o.d;apply_theme(o.scope.app,theme);d.resize(1100,900)
    d.saved_setup=lambda **kw:setup(Path('D:/Synthetic'));d.open_trainer_setup_button.show();d._actions()
    d.open_trainer_setup_button.click();d.trainer_setup_saved()
    assert d.setup_guidance.isVisible() and not o.tasks
    capture(d,theme+'-anima-held-guidance','01_setup_saved')
    d.preview_button.click();settle(o)
    def edit(_):d.run_name.setText('parent-current-choice')
    d.reviewRetained.connect(edit);d.prepare_button.click();settle(o)
    primary(d,d.open_button);assert d._anima_source_held and not d.recover_button.isEnabled()
    capture(d,theme+'-anima-held-guidance','02_source_held')
    d.reviewRetained.disconnect(edit);p=d._prepared;d.service.open_review=lambda path:(p,None,d.qualification_path)
    d.open_button.click();settle(o);assert not d._anima_source_held and d._prepared is p
    primary(d,None);capture(d,theme+'-anima-held-guidance','03_exact_reopened')
