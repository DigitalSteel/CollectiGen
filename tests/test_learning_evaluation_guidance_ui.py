"""Comparison guide and visible source workflow;comparison IO/consumers intercepted."""
import hashlib,json
from pathlib import Path

import pytest
from PySide6.QtCore import QPoint,Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QMessageBox

from core.training_evaluation import KEY,evaluation_cells
from test_learning_evaluation_outcomes_ui import comparison,terminal
from test_learning_evaluation_completion_ui import owner
from test_learning_evaluation_intents_ui import caller
from test_learning_focused_help_ui import library,wait_for,capture
from test_learning_setup_export_review_ui import read,scroll
from test_learning_guided_review_completion_ui import guided_source_font


def primary(d,expected):
    buttons=(d.open_generate,d.use_template,d.create,d.queue_missing,d.preview_button,d.refresh,d.save_note,d.generate)
    assert [b for b in buttons if b.property('primary')]==([expected] if expected is not None else [])


def complete(o):
    t=o.tasks[-1];value=t.work(type('Job',(),{'cancel_requested':False})())
    terminal(t,'complete',value);return value


def test_exact_comparison_guide_preserves_prior_topics_and_contexts():
    from qt_app.help_content import SECTION_HELP
    from qt_app.learning_help_search import LEARNING_CONTEXT_TOPICS
    data=json.loads(Path('resources/learning/bundled_topics.json').read_bytes())
    before=json.loads(Path('docs/patches/LRN-01G93B2-reviewed-identity.json').read_bytes())
    current=json.loads(Path('docs/patches/LRN-01G94B2-reviewed-identity.json').read_bytes())
    prior=data['topics'][:before['topic_count']]
    assert hashlib.sha256(json.dumps(prior,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()).hexdigest()==current['previous_topic_objects_sha256']
    assert {k:LEARNING_CONTEXT_TOPICS[k] for k in before['context_topics']}==before['context_topics']
    t=next(t for t in data['topics'] if t['topic_id']=='learning:training-comparison')
    assert t['body']==SECTION_HELP['training-comparison'] and LEARNING_CONTEXT_TOPICS['training-comparison']==t['topic_id']
    for text in ('64 images','32 images','Save Observation','Save Note','Save, Discard or Cancel',
                 'stop request is not an undo','Closing a reader never replays','one selected verified result',
                 'Reading guidance changes no Image Knowledge','remain separately unqualified'):
        assert text.casefold() in t['body'].casefold()


@pytest.mark.parametrize('theme',['light','dark'])
def test_visible_comparison_steps_observation_experts_and_exact_guide(owner,library,theme,monkeypatch,guided_source_font):
    from qt_app.theme import apply_theme
    o=owner;d=o.d;apply_theme(o.scope.app,theme);d.resize(1000,820);o.scope.settle(2)
    group=theme+'-comparison-guidance';requests=[];d.generationRequested.connect(requests.append)
    assert d.help_button.isVisible() and not d.expert_tools.isVisible();primary(d,d.open_generate)
    capture(d,group,'01_template_start')
    QTest.mouseClick(d.use_template,Qt.LeftButton)
    assert d._template_plan is not None;primary(d,d.create)
    QTest.keyClicks(d.prompts,'Synthetic cube');capture(d,group,'02_adopted_template')
    QTest.mouseClick(d.create,Qt.LeftButton);complete(o)
    assert d.session is not None and not d.spec.isVisible();primary(d,d.queue_missing)
    capture(d,group,'03_saved_comparison')
    QTest.mouseClick(d.queue_missing,Qt.LeftButton);value=complete(o)
    assert o.routes==[value] and not requests
    key=evaluation_cells(d.session)[0].key
    row={'job_id':'gen-'+'1'*32,'sha256':'f'*64,'path':'D:/Synthetic/not-read.png','comparable':True,'state':'verified'}
    monkeypatch.setattr(o.module,'matched_results',lambda *a,**kw:{key:[row]})
    monkeypatch.setattr(o.module,'_read',lambda *a,**kw:pytest.fail('Actual image read forbidden'))
    QTest.mouseClick(d.refresh,Qt.LeftButton);complete(o)
    item=d.items.topLevelItem(0)
    QTest.mouseClick(d.items.viewport(),Qt.LeftButton,pos=d.items.visualItemRect(item).center())
    assert 'Choose Preview Comparison' in d.preview_titles[0].text()
    primary(d,d.preview_button);capture(d,group,'04_verified_selection')
    QTest.mouseClick(d.preview_button,Qt.LeftButton)
    assert d._task is o.tasks[-1]  # Only the request is exercised;actual pixels remain C.
    terminal(o.tasks[-1],'cancelled',None)
    d.notes.setFocus();QTest.keyClicks(d.notes,'Synthetic personal observation')
    primary(d,d.save_note);capture(d,group,'05_observation_draft')
    QTest.mouseClick(d.save_note,Qt.LeftButton);complete(o)
    assert d.session.target_context[KEY]['reviews'][key]['notes']=='Synthetic personal observation'
    assert not d.has_unsaved_changes();primary(d,d.preview_button)
    capture(d,group,'06_observation_saved')
    QTest.mouseClick(d.expert_toggle,Qt.LeftButton,pos=QPoint(8,d.expert_toggle.height()//2))
    assert d.expert_tools.isVisible() and d.recover_saved.isEnabled() and d.generate.isEnabled()
    primary(d,d.preview_button);capture(d,group,'07_expert_tools')
    QTest.mouseClick(d.generate,Qt.LeftButton);assert len(requests)==1
    guide,lib=read(d,library)
    assert lib._context=='training-comparison' and lib._current.topic.topic_id=='learning:training-comparison'
    reader=lib._reader
    scroll(reader.guide,reader,group,'08_full_guide')
    reader.guide.setFocus();QTest.keyClick(reader.guide,Qt.Key_F,Qt.ControlModifier)
    QTest.keyClicks(reader.find_text,'stop request is not an undo');QTest.keyClick(reader.find_text,Qt.Key_Return)
    assert reader.guide.textCursor().hasSelection();capture(reader,group,'09_guide_find')
    reader.close();lib.close();guide.close();o.scope.settle(2)
    d.activateWindow();d.help_button.setFocus();wait_for(d.help_button.hasFocus)
    QTest.keyClick(d.help_button,Qt.Key_F1)
    wait_for(lambda:d.help_button._help_dialog is not None and d.help_button._help_dialog.isVisible())
    d.help_button._help_dialog.close();assert len(requests)==1 and len(o.routes)==1


def test_returned_template_has_adopt_primary_without_automatic_adoption(caller):
    o=caller;d=o.source;primary(d,d.open_generate)
    QTest.mouseClick(d.open_generate,Qt.LeftButton);o.opened[-1]['on_opened'](o.gen)
    assert d._template_plan is None
    o.gen.training_comparison_return_requested.emit();primary(d,d.use_template)
    assert d._template_plan is None
    QTest.mouseClick(d.use_template,Qt.LeftButton);primary(d,d.create)
    assert d._template_plan is not None
    o.gen.workspace_closed.emit();primary(d,d.create)


def test_learning_note_refusal_and_failed_save_do_not_save_observation(owner,library,monkeypatch):
    from test_learning_evaluation_completion_ui import dirty
    o=owner;d=o.d;dirty(o);guide,lib=read(d,library);lib._reader.close()
    QTest.mouseClick(lib.notes_button,Qt.LeftButton);QTest.keyClicks(lib.note,'Synthetic comparison Learning Note')
    monkeypatch.setattr(QMessageBox,'warning',lambda *a,**kw:QMessageBox.Cancel)
    QTest.mouseClick(d.save_note,Qt.LeftButton)
    assert lib._note_dirty() and d.has_unsaved_changes() and not o.tasks
    save=library[0].save_note
    def fail(*a,**kw):raise OSError('Synthetic comparison Learning Note save failed')
    monkeypatch.setattr(library[0],'save_note',fail);QTest.mouseClick(lib.save_note_button,Qt.LeftButton)
    wait_for(lambda:lib._task is None)
    QTest.mouseClick(d.save_note,Qt.LeftButton);assert not o.tasks and d.has_unsaved_changes()
    monkeypatch.setattr(library[0],'save_note',save);QTest.mouseClick(lib.save_note_button,Qt.LeftButton)
    wait_for(lambda:lib._task is None and not lib._note_dirty())
    lib.close();guide.close();o.scope.settle(2)
    assert not o.tasks and d.has_unsaved_changes() and not o.calls
    QTest.mouseClick(d.save_note,Qt.LeftButton);complete(o)
    assert not d.has_unsaved_changes() and o.calls[-1][0]=='save'
