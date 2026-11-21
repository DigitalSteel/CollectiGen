"""Exact Preparation Impact guidance and retained evidence; controlled image tasks."""
from dataclasses import replace
from pathlib import Path
import hashlib,json
from types import SimpleNamespace as NS

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QMessageBox

from test_learning_preparation_impact_completion_ui import impact,start,work,terminal,read as synthetic_read
from test_learning_focused_help_ui import capture,library,wait_for
from test_learning_setup_export_review_ui import read,scroll
from test_learning_guided_review_completion_ui import guided_source_font


def test_exact_impact_guide_preserves_all_prior_topics_and_bindings():
    from qt_app.help_content import SECTION_HELP
    from qt_app.learning_help_search import LEARNING_CONTEXT_TOPICS
    from test_learning_bundled_topics import _assert_source_boundary
    d=json.loads(Path('resources/learning/bundled_topics.json').read_bytes())
    current=json.loads(Path('docs/patches/LRN-01G100A2-reviewed-identity.json').read_bytes())
    prior=json.loads(Path('docs/patches/LRN-01G99A2-reviewed-identity.json').read_bytes())
    # Current full-cohort identity belongs to the central snapshot; this historical transition owns its article.
    assert all(LEARNING_CONTEXT_TOPICS[k]==v for k,v in prior['context_topics'].items())
    topic=next(t for t in d['topics'] if t['topic_id']=='learning:preparation-impact')
    assert topic['body']==SECTION_HELP['preparation-impact'];_assert_source_boundary(topic)
    for words in ['Not assessed','unknown until generated','Filtering changes the view','Review Original Assessment','transient','Save Note','Finishing a reader never replays','native execution','installed-package']:
        assert words.casefold() in topic['body'].casefold()


@pytest.mark.parametrize('kind',['complete','failed','cancelled'])
@pytest.mark.parametrize('stale',[False,True])
def test_original_review_uses_actual_captured_report_without_repeating_check(impact,kind,stale):
    o=impact;t=start(o);work(t);terminal(t,kind)
    if stale:o.d.context=replace(o.context,images=(Path('new-scope.png'),))
    before=(len(o.tasks),len(o.calls),len(o.cancelled));o.d.review_button.click()
    assert o.d._impact_original_view and o.d.report is None and o.d._impact_original_report is o.report
    assert o.d.heading.text()=='Original assessment for 2 images' and o.d.rows.topLevelItemCount()==2
    assert 'read-only' in o.d.original_details.toPlainText()
    assert o.d.check_button.isVisible()==(not stale)
    assert (len(o.tasks),len(o.calls),len(o.cancelled))==before
    o.d.outcome_filter.setCurrentIndex(o.d.outcome_filter.findData('unavailable'))
    assert o.d.rows.topLevelItemCount()==0 and 'new-scope' not in o.d.page_label.text()
    o.d.outcome_filter.setCurrentIndex(0);o.d.steps_toggle.click()
    assert o.d.rows.topLevelItemCount()==2 and o.d.steps.isVisible()
    assert (len(o.tasks),len(o.calls),len(o.cancelled))==before


@pytest.mark.parametrize('kind',['invalid','cancelled-report','uncaptured','error'])
def test_diagnostic_review_does_not_invent_completed_counts(impact,kind):
    o=impact
    if kind=='invalid':o.service.preview=lambda *a,**k:NS(forged=True)
    elif kind=='cancelled-report':o.service.preview=lambda *a,**k:replace(o.report,items=(),cancelled=True)
    elif kind=='error':
        def fail(*a,**k):raise OSError('Synthetic retained assessment error')
        o.service.preview=fail
    t=start(o)
    if kind!='uncaptured':work(t)
    terminal(t,'failed' if kind=='error' else 'complete',o.report)
    o.d.review_button.click()
    assert o.d._impact_original_view and o.d._impact_original_report is None
    assert o.d.rows.topLevelItemCount()==0 and 'No complete checked image counts' in o.d.original_details.toPlainText()
    assert len(o.calls)==0


@pytest.mark.parametrize('marker',['collectigenLearningLibraryOwner','collectigenLearningSearchOwner'])
def test_reading_refusal_requires_new_original_review_click(impact,marker):
    o=impact;t=start(o);work(t);terminal(t);r=synthetic_read(o,marker)
    o.d.review_button.click();assert not o.d._impact_original_view and r.isVisible()
    r.refuse=False;r.close();assert not o.d._impact_original_view
    o.d.review_button.click();assert o.d._impact_original_view and len(o.calls)==1


@pytest.mark.parametrize('change',['context','row','new-reader'])
def test_changes_during_reading_abandon_original_inspection(impact,change):
    o=impact;t=start(o);work(t);terminal(t);r=synthetic_read(o);r.refuse=False;original=r.closeEvent
    def mutate(event):
        if change=='context':o.d.context=replace(o.context,images=(Path('foreign.png'),))
        elif change=='row':o.d._impact_returns.append(dict(o.d._impact_returns[-1]))
        else:synthetic_read(o)
        original(event)
    r.closeEvent=mutate;o.d.review_button.click()
    assert not o.d._impact_original_view and len(o.calls)==1 and len(o.tasks)==1


def test_explicit_current_recheck_resets_original_view_but_keeps_history(impact):
    o=impact;t=start(o);work(t);terminal(t);o.d.review_button.click();row=o.d._impact_returns[-1]
    o.d.check_button.click()
    assert len(o.tasks)==2 and not o.d._impact_original_view and not o.d.original_details.isVisible()
    assert row['checked_report'] is o.report and len(o.calls)==1 and not o.d.review_button.isEnabled()
    work(o.tasks[-1]);terminal(o.tasks[-1]);assert len(o.calls)==2 and len(o.d._impact_returns)==2


def test_held_original_view_cannot_dispatch_a_changed_scope(impact):
    o=impact;t=start(o);work(t);terminal(t);o.state['current']=False;o.d.review_button.click()
    assert o.d._impact_original_view and not o.d.check_button.isVisible()
    o.d._start();assert len(o.tasks)==1 and len(o.calls)==1
    o.d.review_button.click();assert o.d._impact_original_view


def test_failed_note_save_blocks_original_review_until_fresh_click(impact,library,monkeypatch):
    o=impact;t=start(o);work(t);terminal(t);guide,lib=read(o.d,library)
    lib._reader.close();lib.notes_button.click();QTest.keyClicks(lib.note,'Synthetic independent preparation note')
    monkeypatch.setattr(QMessageBox,'warning',lambda *a,**k:QMessageBox.Cancel)
    o.d.review_button.click();assert not o.d._impact_original_view and lib._note_dirty()
    save=library[0].save_note
    def fail(*a,**k):raise OSError('Synthetic note save failure')
    monkeypatch.setattr(library[0],'save_note',fail);lib.save_note_button.click();wait_for(lambda:lib._task is None)
    o.d.review_button.click();assert not o.d._impact_original_view and lib._note_dirty()
    monkeypatch.setattr(library[0],'save_note',save);lib.save_note_button.click();wait_for(lambda:lib._task is None and not lib._note_dirty())
    lib.close();guide.close();o.scope.settle(2);assert not o.d._impact_original_view and len(o.calls)==1
    o.d.review_button.click();assert o.d._impact_original_view and len(o.calls)==1


@pytest.mark.parametrize('theme',['light','dark'])
def test_visible_current_original_error_and_exact_guide(impact,library,guided_source_font,theme):
    from qt_app.theme import apply_theme
    o=impact;d=o.d;apply_theme(o.scope.app,theme);group=theme+'-preparation-guidance'
    t=start(o);o.scope.settle();capture(d,group,'01_checking')
    work(t);terminal(t);o.scope.settle();capture(d,group,'02_current_assessment')
    assert d.report is o.report and not d.original_details.isVisible()
    assert d.close_button.property('primary')
    guide,lib=read(d,library);assert lib._context=='preparation-impact' and lib._current.topic.topic_id=='learning:preparation-impact'
    scroll(lib._reader.guide,lib._reader,group,'03_full_guide');lib._reader.close();lib.close();guide.close();o.scope.settle(2)
    d.activateWindow();d.help_button.setFocus();wait_for(d.help_button.hasFocus);QTest.keyClick(d.help_button,Qt.Key_F1)
    wait_for(lambda:d.help_button._help_dialog is not None and d.help_button._help_dialog.isVisible());d.help_button._help_dialog.close()
    o.state['current']=False;d.review_button.click();o.scope.settle();capture(d,group,'04_original_assessment')
    assert d._impact_original_report is o.report and not d.check_button.isVisible()
    assert len(o.calls)==1
    o.state['current']=True;d.review_button.click()
    def fail(*a,**k):raise OSError('Synthetic current evidence is unavailable')
    o.service.preview=fail;d.check_button.click();work(o.tasks[-1]);terminal(o.tasks[-1],'failed');d.review_button.click()
    o.scope.settle();capture(d,group,'05_diagnostic_no_counts')
    assert d._impact_original_report is None and d.rows.topLevelItemCount()==0 and d.close_button.property('primary')
    assert d.original_details.toPlainText().count('Synthetic current evidence is unavailable')==1
    d.close_button.click();assert o.finished==[0]


def test_original_inspection_display_failure_keeps_raw_evidence_and_return(impact,monkeypatch):
    o=impact;t=start(o);work(t);terminal(t);row=o.d._impact_returns[-1]
    def fail(*args):raise RuntimeError('Synthetic inspection display failure')
    monkeypatch.setattr(o.d.original_details,'setPlainText',fail);o.d.review_button.click()
    assert row['checked_report'] is o.report and row['inspection_presented'] is False
    assert row['inspection_error']=='Synthetic inspection display failure' and len(o.calls)==1
    o.d.reject();assert o.finished==[0]


def test_original_inspection_cannot_reenter_return_or_new_check(impact,monkeypatch):
    o=impact;t=start(o);work(t);terminal(t);original=o.d.original_details.setPlainText
    def reenter(text):o.d.reject();o.d.accept();o.d._start();original(text)
    monkeypatch.setattr(o.d.original_details,'setPlainText',reenter);o.d.review_button.click()
    assert o.d._impact_original_view and not o.finished and len(o.tasks)==1 and len(o.calls)==1
