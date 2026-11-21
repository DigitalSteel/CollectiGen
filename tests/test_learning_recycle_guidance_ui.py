"""Exact recovery guidance and original-outcome inspection; synthetic source only."""
from dataclasses import replace
from pathlib import Path
import hashlib,json
from types import SimpleNamespace as NS

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QMessageBox

from test_learning_recycle_purge_receipt_ui import recycle,run
from test_learning_recycle_task_custody_ui import owner,begin_read,terminal,read as synthetic_read
from test_learning_focused_help_ui import library,capture,wait_for
from test_learning_setup_export_review_ui import read,scroll
from test_learning_guided_review_completion_ui import guided_source_font


def test_exact_recycle_article_preserves_prior_objects_and_bindings():
    from qt_app.help_content import SECTION_HELP
    from qt_app.learning_help_search import LEARNING_CONTEXT_TOPICS
    from test_learning_bundled_topics import _assert_source_boundary
    d=json.loads(Path('resources/learning/bundled_topics.json').read_bytes())
    current=json.loads(Path('docs/patches/LRN-01G101A3-reviewed-identity.json').read_bytes())
    prior=json.loads(Path('docs/patches/LRN-01G100A2-reviewed-identity.json').read_bytes())
    historical=d['topics'][:current['topic_count']]
    assert len(historical)==115 and current['context_count']==108
    assert hashlib.sha256(json.dumps(historical[:-1],sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()).hexdigest()==current['previous_topic_objects_sha256']
    assert all(LEARNING_CONTEXT_TOPICS[k]==v for k,v in prior['context_topics'].items())
    t=historical[-1];assert t['topic_id']=='learning:recycle-recovery'
    assert t['body']==SECTION_HELP['recycle-recovery'];_assert_source_boundary(t)
    for words in ['Cancel is the default','not a checked deletion receipt','Review Original Outcomes','transient','physical worker drain','Save Note','Finishing a reader never replays']:
        assert words.casefold() in t['body'].casefold()


@pytest.mark.parametrize('kind',['complete','failed','cancelled','uncaptured'])
@pytest.mark.parametrize('stale',[False,True])
def test_original_task_inspection_never_repeats_source_work(owner,kind,stale):
    o=owner;t=begin_read(o)
    if kind!='uncaptured':run(t)
    terminal(t,'complete' if kind=='uncaptured' else kind)
    if stale:o.state.recycle=NS()
    before=(len(o.tasks),len(o.calls),len(o.refreshes),len(o.bookkeeping),len(o.values))
    QTest.mouseClick(o.d.review_original_button,Qt.LeftButton)
    text=o.d.original_details.toPlainText()
    assert o.d.original_details.isVisible() and 'Original outcomes — read-only' in text
    assert ('Actual task return captured: no' if kind=='uncaptured' else 'Actual task return captured: yes') in text
    assert 'Checked per-item receipts: 0' in text and 'not a current file check' in text
    assert (len(o.tasks),len(o.calls),len(o.refreshes),len(o.bookkeeping),len(o.values))==before


@pytest.mark.parametrize('valid',[False,True])
def test_original_purge_receipt_distinguishes_checked_return_from_diagnostic(owner,valid):
    from test_learning_recycle_purge_receipt_ui import begin
    o=owner
    if not valid:o.service.apply_purge=lambda *a,**k:NS(forged=True)
    t=begin(o)
    def progress(current,*args):
        if current:raise OSError('Synthetic error after exact receipt')
    with pytest.raises((OSError,RuntimeError,ValueError)):run(t,progress=progress)
    terminal(t,'failed');row=o.d._purge_receipts[-1]
    before=(len(o.tasks),len(o.calls),len(o.refreshes))
    o.d.review_original_button.click();text=o.d.original_details.toPlainText()
    assert 'Actual service return captured: yes' in text
    assert f'Checked exact-item receipts: {2 if valid else 0}' in text
    assert ('Checked item one: purged' in text)==valid
    assert row['raw_return'] is not None and (len(o.tasks),len(o.calls),len(o.refreshes))==before


def test_partial_checked_records_and_reported_history_stay_separate(owner):
    o=owner;t=begin_read(o);run(t);terminal(t,'failed')
    row=o.d._recycle_returns[-1];row['known']={'records':[replace(o.records[0],status='restored')],'invalid':True}
    o.d._recycle_history_returns.append({'raw_outcomes':object(),'snapshot':(NS(status='complete',previous_path='D:/Synthetic/Previous',current_path='D:/Synthetic/Current'),),'presentation_held':True,'duplicate_delivery':True})
    o.d.review_original_button.click();text=o.d.original_details.toPlainText()
    assert 'Checked item one: restored' in text and 'No complete checked batch' in text
    assert 'Reported History status: complete' in text and 'not a new check or an independent verification' in text
    assert 'Presentation held: yes' in text and 'Duplicate delivery: yes' in text


@pytest.mark.parametrize('change',['source','evidence','new-reading'])
def test_inspection_abandons_if_reading_changes_context(owner,change):
    o=owner;t=begin_read(o);run(t);terminal(t);r=synthetic_read(o);r.refuse=False;original=r.closeEvent
    def close(event):
        if change=='source':o.state.recycle=NS()
        elif change=='evidence':o.d._recycle_returns.append(dict(o.d._recycle_returns[-1]))
        else:synthetic_read(o)
        original(event)
    r.closeEvent=close;o.d.review_original_button.click()
    assert not o.d.original_details.isVisible()


def test_inspection_and_paging_are_bounded_and_do_not_read_files(owner):
    o=owner;t=begin_read(o);run(t);terminal(t)
    row=o.d._recycle_returns[-1];row['known']={'records':[replace(o.records[0],id=f'item-{n}') for n in range(120)]}
    before=len(o.refreshes);o.d.review_original_button.click()
    assert o.d.evidence_page_label.text()=='Original evidence page 1 of 3'
    assert 'Checked item item-49' not in o.d.original_details.toPlainText()
    o.d.evidence_next.click();assert 'Checked item item-49' in o.d.original_details.toPlainText()
    o.d.evidence_next.click();assert 'Checked item item-119' in o.d.original_details.toPlainText()
    assert not o.d.evidence_next.isEnabled();o.d.evidence_previous.click()
    assert o.d.evidence_page_label.text()=='Original evidence page 2 of 3' and len(o.refreshes)==before


def test_inspection_cannot_reenter_close_or_operation(owner,monkeypatch):
    o=owner;t=begin_read(o);run(t);terminal(t);original=o.d.original_details.setPlainText
    def display(text):o.d.reject();o.d.accept();o.d.purge_selected();original(text)
    monkeypatch.setattr(o.d.original_details,'setPlainText',display)
    o.d.review_original_button.click();assert o.d.original_details.isVisible() and not o.finished and len(o.tasks)==1 and not o.calls


def test_failed_inspection_preserves_evidence_and_close(owner,monkeypatch):
    o=owner;t=begin_read(o);run(t);terminal(t);row=o.d._recycle_returns[-1]
    def fail(*a):raise RuntimeError('Synthetic inspection display failure')
    monkeypatch.setattr(o.d.original_details,'setPlainText',fail);o.d.review_original_button.click()
    assert o.d._recycle_returns[-1] is row and row['returned']['value']=={'actual':'captured'}
    assert 'could not be displayed' in o.d.operation_status.text();o.d.reject();assert o.finished==[0]


def test_inspection_disabled_until_original_task_settles(owner):
    o=owner;t=begin_read(o)
    assert not o.d.review_original_button.isEnabled() and 'Wait for the original' in o.d.review_original_button.toolTip()
    run(t);terminal(t)
    assert o.d.review_original_button.isEnabled();o.d.review_original_button.click()
    assert o.d.original_details.isVisible()


def test_empty_recycle_source_disables_file_actions(owner):
    o=owner;o.scope.settle()
    assert o.d.records.rowCount()==0
    assert not any(b.isEnabled() for b in (o.d.restore_button,o.d.ingest_button,o.d.library_button,o.d.purge_button))


@pytest.mark.parametrize('change',['source','reading'])
def test_inspection_display_change_abandons_view_without_losing_return(owner,monkeypatch,change):
    o=owner;t=begin_read(o);run(t);terminal(t);row=o.d._recycle_returns[-1]
    original=o.d.original_details.setPlainText
    def display(text):
        original(text)
        if change=='source':o.state.recycle=NS()
        else:synthetic_read(o)
    monkeypatch.setattr(o.d.original_details,'setPlainText',display);o.d.review_original_button.click()
    assert not o.d.original_details.isVisible() and o.d._recycle_returns[-1] is row
    assert 'changed during inspection' in o.d.operation_status.text() and len(o.tasks)==1


def test_failed_learning_note_save_requires_fresh_inspection_click(owner,library,monkeypatch):
    o=owner;t=begin_read(o);run(t);terminal(t);guide,lib=read(o.d,library)
    assert lib._context=='recycle-recovery' and lib._current.topic.topic_id=='learning:recycle-recovery'
    lib._reader.close();lib.notes_button.click();QTest.keyClicks(lib.note,'Synthetic recovery reading note')
    monkeypatch.setattr(QMessageBox,'warning',lambda *a,**k:QMessageBox.Cancel)
    o.d.review_original_button.click();assert lib._note_dirty() and not o.d.original_details.isVisible()
    save=library[0].save_note
    def fail(*a,**k):raise OSError('Synthetic Learning Note save failure')
    monkeypatch.setattr(library[0],'save_note',fail);lib.save_note_button.click();wait_for(lambda:lib._task is None)
    o.d.review_original_button.click();assert lib._note_dirty() and not o.d.original_details.isVisible()
    monkeypatch.setattr(library[0],'save_note',save);lib.save_note_button.click();wait_for(lambda:lib._task is None and not lib._note_dirty())
    assert library[0].note('learning:recycle-recovery')=='Synthetic recovery reading note'
    lib.close();guide.close();o.scope.settle(2);assert not o.d.original_details.isVisible()
    o.d.review_original_button.click();assert o.d.original_details.isVisible() and len(o.tasks)==1


@pytest.mark.parametrize('theme',['light','dark'])
def test_visible_exact_guide_original_evidence_and_return(owner,library,guided_source_font,theme):
    from qt_app.theme import apply_theme
    o=owner;d=o.d;apply_theme(o.scope.app,theme);group=theme+'-recycle-guidance'
    capture(d,group,'01_empty_entry');d.review_original_button.click()
    assert 'No original outcomes' in d.original_details.toPlainText()
    capture(d,group,'02_empty_original')
    guide,lib=read(d,library);scroll(lib._reader.guide,lib._reader,group,'03_full_guide')
    lib._reader.close();lib.close();guide.close();o.scope.settle(2)
    d.activateWindow();d.help_button.setFocus();wait_for(d.help_button.hasFocus);QTest.keyClick(d.help_button,Qt.Key_F1)
    wait_for(lambda:d.help_button._help_dialog is not None and d.help_button._help_dialog.isVisible());d.help_button._help_dialog.close()
    # A populated synthetic source via Refresh and real table gestures,without
    # starting a restore/move/delete. The later failed task is fixture evidence.
    active=replace(o.records[0],status='active')
    o.service.page=lambda **kwargs:NS(page=0,items=(active,),total=1,page_size=24,issues=())
    d.refresh_records();o.scope.settle()
    QTest.mouseClick(d.records.viewport(),Qt.LeftButton,pos=d.records.visualItemRect(d.records.item(0,0)).center())
    selected=d._selected_record_ids();assert selected==('one',)
    d.review_original_button.click();assert d._selected_record_ids()==selected
    capture(d,group,'04_populated_original')
    t=begin_read(o);run(t);terminal(t,'failed');d.review_original_button.click();o.scope.settle()
    capture(d,group,'05_original_error');assert 'Synthetic late task failure' in d.original_details.toPlainText()
    assert not d.tabs.isEnabled() and d._selected_record_ids()==selected
    scroll(d.original_details,d,group,'06_full_original')
    d.reject();assert o.finished==[0]
