"""Exact source guide/F1 with generated maintenance; no actual host or writer."""
from pathlib import Path
from threading import Event
import json
import pytest
from PySide6.QtCore import Qt,QPoint
from PySide6.QtGui import QShortcut
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QMainWindow,QPushButton,QDialogButtonBox,QMessageBox
from shiboken6 import isValid
from core.image_identity_correction import ImageIdentityCorrectionItem,ImageIdentityCorrectionPreview
from test_learning_image_tag_maintenance_lifetime import owner,preview
from test_learning_focused_help_ui import library,wait_for,capture
from test_learning_rule_intent_ui import reading


def button(root,name):return next(b for b in root.findChildren(QPushButton) if b.accessibleName()==name)


def test_exact_maintenance_guide_context_and_unchanged_cohort():
    from qt_app.help_content import SECTION_HELP
    from qt_app.learning_help_search import LEARNING_CONTEXT_TOPICS
    d=json.loads(Path('resources/learning/bundled_topics.json').read_bytes());topic=next(t for t in d['topics'] if t['topic_id']=='learning:image-tag-maintenance')
    assert topic['body']==SECTION_HELP['image-tag-maintenance'] and LEARNING_CONTEXT_TOPICS['image-tag-maintenance']==topic['topic_id']
    for term in ['already-confirmed','separately meaningful','each image','scope','displayed rows','other pages','not processed','stale','Review Removed Tag','independently','Review Correction Changes','Save Note','never replays','already-authorized']:
        # Case does not change the user's meaning.
        assert term.lower() in topic['body'].lower(),term


@pytest.mark.parametrize('theme',['dark','light'])
def test_borrowed_f1_exact_guide_find_return_and_same_checked_scope(owner,library,theme):
    from qt_app.dataset_page import _ImageTagMaintenanceDialog
    from qt_app.theme import apply_theme
    apply_theme(owner.scope.app,theme,False);w=owner.w;preview(w)
    frame=QMainWindow();frame.setCentralWidget(w);owner.scope.show(frame,size=(1180,760));owner.d.hide()
    borrowed=_ImageTagMaintenanceDialog(w);owner.scope.show(borrowed,size=(1180,760))
    assert len(borrowed.findChildren(QShortcut))==1
    before=(w._matching_preview,set(w._matching_selected),w._history_correction_target,dict(w._matching_scope))
    borrowed.activateWindow();w.matching_tree.setFocus();wait_for(w.matching_tree.hasFocus)
    capture(borrowed,theme+'-maintenance-guide','01_same_correction_scope')
    QTest.keyClick(w.matching_tree,Qt.Key_F1);wait_for(lambda:w.help_button._help_dialog is not None)
    g=w.help_button._help_dialog;assert g.windowTitle()=='Image Tag Maintenance Help' and g.parentWidget() is borrowed
    # Repeated F1 raises the same guide,not a second dispatch or a duplicate Help.
    borrowed.activateWindow();w.matching_tree.setFocus();QTest.keyClick(w.matching_tree,Qt.Key_F1);assert w.help_button._help_dialog is g
    capture(g,theme+'-maintenance-guide','02_exact_maintenance_guide')
    QTest.mouseClick(button(g,'Open offline Learning Library'),Qt.LeftButton)
    wait_for(lambda:library[1] and library[1][-1]._task is None and library[1][-1]._reader is not None)
    l=library[1][-1];r=l._reader;assert l._context=='image-tag-maintenance' and l._current.topic.topic_id=='learning:image-tag-maintenance'
    QTest.keyClick(r.guide,Qt.Key_F,Qt.ControlModifier);QTest.keyClicks(r.find_text,'other pages');QTest.keyClick(r.find_text,Qt.Key_Return)
    assert 'Match ' in r.find_status.text();capture(r,theme+'-maintenance-guide','03_find_checked_page_scope')
    QTest.mouseClick(button(r,'Return to Learning Library'),Qt.LeftButton);l.close();g.close()
    wait_for(lambda:not w.has_active_background_work())
    assert before==(w._matching_preview,w._matching_selected,w._history_correction_target,w._matching_scope)
    capture(borrowed,theme+'-maintenance-guide','04_same_result_returned')
    QTest.mouseClick(borrowed.findChild(QDialogButtonBox).button(QDialogButtonBox.Close),Qt.LeftButton)
    assert not borrowed.isVisible() and not w._shutdown_requested
    # Return widget to its fixture owner for ordinary cleanup.
    owner.d.layout().insertWidget(0,w);borrowed.deleteLater();frame.close()


@pytest.mark.parametrize('theme',['dark','light'])
def test_note_refuses_history_then_deliberate_exact_history_retry(owner,library,monkeypatch,theme):
    from qt_app.theme import apply_theme
    apply_theme(owner.scope.app,theme,False);w=owner.w;preview(w);g,l=reading(w,library);l._reader.close()
    l.note.setPlainText('Generated maintenance guide note');calls=[]
    monkeypatch.setattr(owner.ui,'open_history',lambda *a,**k:calls.append((a,k)))
    monkeypatch.setattr(QMessageBox,'warning',lambda *a,**k:QMessageBox.Cancel)
    capture(l,theme+'-maintenance-note','01_unsaved_note')
    QTest.mouseClick(w.matching_undo_button,Qt.LeftButton)
    assert l.isVisible() and not calls and w._history_correction_target[1]=='generated-operation'
    QTest.mouseClick(l.save_note_button,Qt.LeftButton);wait_for(lambda:l._task is None and not l._note_dirty())
    l.close();g.close();wait_for(lambda:not w.has_active_background_work());QTest.qWait(25)
    assert not calls;capture(owner.d,theme+'-maintenance-note','02_no_automatic_history_replay')
    QTest.mouseClick(w.matching_undo_button,Qt.LeftButton)
    assert len(calls)==1 and calls[0][1]['operation_target']=='generated-operation'


@pytest.mark.parametrize('theme',['dark','light'])
def test_real_guide_search_refuses_new_check_without_replay(owner,monkeypatch,theme):
    from qt_app.theme import apply_theme
    import qt_app.learning_help_search as helper
    from core.learning_help_catalog import help_guide_topics
    apply_theme(owner.scope.app,theme,False);w=owner.w;preview(w)
    topics=help_guide_topics([('generated:maintenance','Generated maintenance','## Scope\n\nChecked pages.','synthetic:G36B')]);monkeypatch.setattr(helper,'bundled_help_topics',lambda:topics)
    entered,release=Event(),Event()
    def held(*a,**k):entered.set();assert release.wait(10);assert not k['should_continue']();raise InterruptedError('Generated guide search cancellation')
    monkeypatch.setattr(helper,'search_help_guides',held)
    QTest.mouseClick(w.help_button,Qt.LeftButton);g=w.help_button._help_dialog
    QTest.mouseClick(button(g,'Search all local Help guides'),Qt.LeftButton);search=g._learning_search_dialog
    try:
        QTest.keyClicks(search.query,'maintenance');QTest.keyClick(search.query,Qt.Key_Return);wait_for(entered.is_set);QTest.qWait(1100)
        assert search.activity.active and 'Elapsed 1' in search.activity_scope.text()
        capture(search,theme+'-maintenance-search','01_delayed_scoped_help_search')
        QTest.mouseClick(w.matching_audit_button,Qt.LeftButton)
        assert not owner.tasks and not w._matching_audit_pending and search._task is not None
        release.set();wait_for(lambda:not isValid(search) or not search.isVisible());QTest.qWait(25)
        assert not owner.tasks and not w._matching_audit_pending
        g.close();capture(owner.d,theme+'-maintenance-search','02_no_automatic_check_replay')
        QTest.mouseClick(w.matching_audit_button,Qt.LeftButton);assert len(owner.tasks)==1
    finally:
        release.set()
        if isValid(search):wait_for(lambda:search._task is None)


def test_page_choice_labels_match_visible_page_only_and_keep_other_pages(owner):
    w=owner.w;items=[ImageIdentityCorrectionItem(Path(f'generated-{i:03}.png'),'generated','will_change',message='Exact generated correction') for i in range(101)]
    w._matching_preview=ImageIdentityCorrectionPreview(101,101,items,checked_count=101);w._matching_by_path={str(i.image):i for i in items};w._matching_selected=set();w._render_matching_preview()
    assert w.matching_include_button.text()=='Check Exact on This Page' and w.matching_exclude_button.text()=='Uncheck This Page'
    QTest.mouseClick(w.matching_include_button,Qt.LeftButton);assert len(w._matching_selected)==100
    QTest.mouseClick(w.matching_next,Qt.LeftButton);assert w.matching_tree.topLevelItemCount()==1
    QTest.mouseClick(w.matching_include_button,Qt.LeftButton);assert len(w._matching_selected)==101
    QTest.mouseClick(w.matching_exclude_button,Qt.LeftButton);assert len(w._matching_selected)==100
    assert '(100)' in w.matching_apply_button.text()
    QTest.mouseClick(w.matching_previous,Qt.LeftButton);assert len(w._matching_selected)==100 and w.matching_tree.topLevelItem(0).checkState(0)==Qt.Checked
