"""Source guidance/retained outcomes and real temporary Learning Note flow.
Execution is deferred to the root milestone's single final validation phase.
"""
from dataclasses import replace
from pathlib import Path
import hashlib,json
from types import SimpleNamespace as NS
import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QMessageBox
from core.relationship_batch import RelationshipBatchRow,RelationshipBatchCompletionError
from test_learning_relationship_workbench_custody_ui import workbench,read as synthetic_read,save
from test_learning_relationship_batch_preview_ui import preview
from test_learning_focused_help_ui import library,capture,wait_for
from test_learning_setup_export_review_ui import read,scroll
from test_learning_guided_review_completion_ui import guided_source_font


def original(o):
    index=o.d.tabs.indexOf(o.d.original_panel)
    QTest.mouseClick(o.d.tabs.tabBar(),Qt.LeftButton,pos=o.d.tabs.tabBar().tabRect(index).center())
    o.d.evidence_review.click()
    return o.d.original_details.toPlainText()


def test_additive_workbench_preview_articles_preserve_reviewed_history():
    from qt_app.help_content import SECTION_HELP
    from qt_app.learning_help_search import LEARNING_CONTEXT_TOPICS
    from test_learning_bundled_topics import _assert_source_boundary
    data=json.loads(Path('resources/learning/bundled_topics.json').read_bytes())
    current=json.loads(Path('docs/patches/LRN-01G102A3-reviewed-identity.json').read_bytes())
    previous=json.loads(Path('docs/patches/LRN-01G101A3-reviewed-identity.json').read_bytes())
    historical=data['topics'][:current['topic_count']]
    assert len(historical)==117 and current['context_count']==110
    assert hashlib.sha256(json.dumps(historical[:-2],sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()).hexdigest()==current['previous_topic_objects_sha256']
    assert all(LEARNING_CONTEXT_TOPICS[k]==v for k,v in previous['context_topics'].items())
    for context in ['relationship-workbench','relationship-batch-preview']:
        article=next(t for t in historical if t['topic_id']=='learning:'+context)
        assert article['body']==SECTION_HELP[context] and LEARNING_CONTEXT_TOPICS[context]==article['topic_id']
        _assert_source_boundary(article)
        assert all(word in article['body'] for word in ['Save Note','Original Outcomes','never replays'])

@pytest.mark.parametrize('kind',['known','publication','unknown','invalid'])
@pytest.mark.parametrize('stale',[False,True])
def test_original_outcome_inspection_never_repeats_workbench_operations(workbench,kind,stale):
    o=workbench
    if kind=='publication':
        def fail():raise RelationshipBatchCompletionError('apply',o.result,RuntimeError('Synthetic following reload failure'))
        o.cfg.on_apply=fail
    elif kind=='unknown':
        def fail():raise RuntimeError('Synthetic unreturned outcome')
        o.cfg.on_apply=fail
    elif kind=='invalid':o.cfg.on_apply=lambda:object()
    o.d.preview(o.plan);row=o.d._workbench_returns[-1];before=list(o.cfg.calls);flags=(o.d.changed,o.d.last_result)
    if stale:o.parent.state=NS()
    text=original(o)
    assert 'Original apply attempt 1' in text and 'Actual service return captured:' in text
    assert o.cfg.calls==before and (o.d.changed,o.d.last_result)==flags and o.d._workbench_returns[-1] is row
    if kind in ['known','publication']:assert 'Original Tag identity: one' in text and 'Isolated snapshot retained: yes' in text
    else:assert 'No checked transaction receipt is inferred' in text


def test_inspection_pages_captured_ids_and_updates_only_on_explicit_snapshot(workbench):
    o=workbench;ids=tuple('tag-'+str(i) for i in range(151))
    o.plan=replace(o.plan,rows=tuple(RelationshipBatchRow(k,'Synthetic Tag','Before','After') for k in ids))
    o.cfg.on_apply=lambda:replace(o.result,tag_ids=ids);save(o);original(o);before=list(o.cfg.calls)
    assert 'page 1 of 4' in o.d.evidence_page_label.text()
    o.d.evidence_next.click();assert 'page 2 of 4' in o.d.evidence_page_label.text() and o.cfg.calls==before
    o.d._workbench_errors.append('Synthetic retained later diagnostic')
    assert 'Synthetic retained later diagnostic' not in o.d.original_details.toPlainText()
    o.d.evidence_review.click()
    assert o.d._original_evidence_page==0 and o.cfg.calls==before
    while o.d.evidence_next.isEnabled():o.d.evidence_next.click()
    assert 'Synthetic retained later diagnostic' in o.d.original_details.toPlainText()


def test_audit_and_child_report_are_not_promoted_to_transaction_receipts(workbench):
    o=workbench;o.d._workbench_audit_reads.append({'raw_return':object(),'error':'Synthetic incomplete audit'})
    o.d._workbench_migration_returns.append({'raw_return':QDialogResult,'reported_changed':True,'unconfirmed':True})
    text=original(o)
    assert 'Recorded entry count: unconfirmed' in text and 'Reported changed flag: True' in text
    assert 'not an independently checked transaction receipt' in text and not o.cfg.calls and not o.d.changed

# A literal returned code,not a live child or a transaction.
QDialogResult=1

@pytest.mark.parametrize('change',['source','reading'])
def test_new_source_or_reader_during_inspection_abandons_view_and_retains_facts(workbench,monkeypatch,change):
    o=workbench;row=save(o)
    o.d.tabs.setCurrentWidget(o.d.original_panel)
    set_text=o.d.original_details.setPlainText
    def display(text):
        set_text(text)
        if change=='source':o.parent.state=NS()
        else:synthetic_read(o)
    monkeypatch.setattr(o.d.original_details,'setPlainText',display);original(o)
    assert o.d.original_details.toPlainText()=='' and o.d._workbench_returns[-1] is row and len(o.cfg.calls)==1
    assert 'changed during inspection' in o.d.status.text()


def test_failed_note_save_holds_inspection_then_real_save_readback_and_return(workbench,library,monkeypatch):
    o=workbench;save(o);guide,lib=read(o.d,library)
    assert lib._context=='relationship-workbench' and lib._current.topic.topic_id=='learning:relationship-workbench'
    lib._reader.close();lib.notes_button.click();QTest.keyClicks(lib.note,'Synthetic relationship review note')
    monkeypatch.setattr(QMessageBox,'warning',lambda *a,**k:QMessageBox.Cancel)
    original(o);assert lib._note_dirty() and o.d.tabs.currentWidget() is not o.d.original_panel
    save_note=library[0].save_note
    def fail(*a,**k):raise OSError('Synthetic note save failure')
    monkeypatch.setattr(library[0],'save_note',fail);lib.save_note_button.click();wait_for(lambda:lib._task is None)
    original(o);assert lib._note_dirty() and len(o.cfg.calls)==1
    monkeypatch.setattr(library[0],'save_note',save_note);lib.save_note_button.click();wait_for(lambda:lib._task is None and not lib._note_dirty())
    assert library[0].note('learning:relationship-workbench')=='Synthetic relationship review note'
    lib.close();guide.close();o.scope.settle(2)
    assert o.d.tabs.currentWidget() is not o.d.original_panel
    assert 'Original apply attempt 1' in original(o) and len(o.cfg.calls)==1


@pytest.mark.parametrize('role',['workbench','preview'])
@pytest.mark.parametrize('theme',['light','dark'])
def test_visible_exact_f1_offline_guide_note_save_and_deliberate_return(request,library,guided_source_font,role,theme):
    from qt_app.theme import apply_theme
    o=request.getfixturevalue(role);d=o.d;apply_theme(o.scope.app,theme);group=theme+'-relationship-'+role
    capture(d,group,'01_entry')
    d.activateWindow();d.help_button.setFocus();wait_for(d.help_button.hasFocus);QTest.keyClick(d.help_button,Qt.Key_F1)
    wait_for(lambda:d.help_button._help_dialog is not None and d.help_button._help_dialog.isVisible())
    d.help_button._help_dialog.close();guide,lib=read(d,library)
    context='relationship-workbench' if role=='workbench' else 'relationship-batch-preview'
    assert lib._context==context and lib._current.topic.topic_id=='learning:'+context
    scroll(lib._reader.guide,lib._reader,group,'02_full_offline_guide')
    lib._reader.close();lib.notes_button.click();note='Synthetic '+context+' note'
    QTest.keyClicks(lib.note,note);lib.save_note_button.click();wait_for(lambda:lib._task is None and not lib._note_dirty())
    assert library[0].note('learning:'+context)==note
    capture(lib,group,'03_saved_note');lib.close();guide.close();o.scope.settle(2)
    assert not o.finished
    if role=='workbench':
        assert 'No original operation outcome' in original(o);capture(d,group,'04_empty_original')
        save(o);original(o);capture(d,group,'05_original_result');scroll(d.original_details,d,group,'06_full_original')
        d.reject();assert o.finished==[0] and len(o.cfg.calls)==1
    else:
        assert d.plan is o.plan and not o.finished
        QTest.mouseClick(d.cancel_button,Qt.LeftButton);assert o.finished==[0]
