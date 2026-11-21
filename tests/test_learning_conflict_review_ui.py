"""Generated decisions/consumers;temporary source fixtures and actual Learning."""
from dataclasses import replace
from pathlib import Path
from threading import Event
from types import SimpleNamespace as NS
import json
import pytest
from PySide6.QtCore import Qt,QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication,QDialog,QDialogButtonBox,QInputDialog,QPlainTextEdit,QPushButton,QMessageBox
from shiboken6 import isValid
from core.conflict_review import ConflictReviewEntry,ConflictReviewQueueResult,ConflictReviewBatchDecisionResult,ConflictReviewDecisionItem
from test_conflict_review_ui import _environment
from test_learning_focused_help_ui import library,wait_for,capture
from test_learning_rule_intent_ui import reading


class Service:
    def __init__(self,entries):self.entries=list(entries);self.calls=[]
    def build_queue(self,paths,**options):
        self.calls.append(('scan',tuple(paths),options.get('rule_id')))
        rows=[e for e in self.entries if e.image in paths and (options.get('include_accepted') or not e.accepted) and (options.get('include_deferred') or not e.deferred)]
        return ConflictReviewQueueResult(rows,scanned=len(paths),matching=len(rows),cancelled=bool(options['should_cancel']()))
    def entries_for_image(self,image,**options):return [e for e in self.entries if e.image==image]
    def _decision(self,entries,decision,reason='',**options):
        self.calls.append((decision,tuple(entries),reason,dict(options)))
        cancelled=bool(options.get('should_cancel',lambda:False)())
        completed=entries[:1] if cancelled else entries
        keys={e.match_identity for e in completed}
        self.entries=[replace(e,accepted=decision=='accepted',accepted_reason=reason,deferred=decision=='deferred',deferred_reason=reason) if e.match_identity in keys else e for e in self.entries]
        items=tuple(ConflictReviewDecisionItem(e.image,'complete' if e in completed else 'interrupted','generated-version' if e in completed else '',error='' if e in completed else 'Generated recovery required') for e in entries)
        operation=options.get('history_operation');opid=operation.operation_id if operation else 'c'*32
        return ConflictReviewBatchDecisionResult('generated-operation',tuple(e.image for e in entries),entries[0].relationship_id,decision,opid,items,cancelled)
    def accept_exceptions(self,entries,reason,**options):return self._decision(entries,'accepted',reason,**options)
    def defer_many(self,entries,reason,**options):return self._decision(entries,'deferred',reason,**options)
    def clear_exceptions(self,entries,**options):return self._decision(entries,'reopened',**options)


def make(scope,tmp_path,monkeypatch,*,readonly=False,two=False,stale=False):
    from PySide6.QtGui import QImage,QColor
    app,ui,state,engine,image,relationship=_environment(tmp_path,monkeypatch,writable=not readonly)
    picture=QImage(96,96,QImage.Format_RGB32);picture.fill(QColor('#407080'));assert picture.save(str(image))
    entry=ConflictReviewEntry(image,'f'*64,'generated-finding','legacy-rating',relationship.id,relationship.label,'image',('safe','questionable'),'Generated incompatible image-wide ratings require review.',owner_label='Image-wide facts',provenance='generated reviewed fixture',rule_version=3)
    entries=[entry];paths=[image]
    if two:
        other=tmp_path/'image-two.png';assert picture.save(str(other));paths.append(other);entries.append(replace(entry,image=other,match_identity='generated-finding-two'))
        state.dataset.images=paths
    service=Service(entries);monkeypatch.setattr(ui,'ConflictReviewService',lambda *a,**k:service)
    d=ui.ConflictReviewDialog(state,scope={'images':[str(p) for p in paths],'relationship_id':'generated:missing-rule' if stale else relationship.id},conflicts=engine)
    scope.show(d,size=(1440,900));return d,service,ui,state


def build(d):
    QTest.mouseClick(d.build_queue,Qt.LeftButton);wait_for(lambda:d._scan_task is None and bool(d.entries))


def state(d):
    return (d.rule.currentData(),d.scope.currentData(),d.include_accepted.isChecked(),d.include_deferred.isChecked(),d.position,tuple((e.image,e.match_identity,e.accepted,e.deferred) for e in d.entries),tuple(e.match_identity for e in d.selected_entries()),d._history_target)


def settle(g,l):
    if l._note_dirty():QTest.mouseClick(l.save_note_button,Qt.LeftButton);wait_for(lambda:l._task is None)
    assert not l._note_dirty();l.close();g.close()


def prompt_answer(scope,reason,group):
    seen=[]
    def fill():
        dialog=QApplication.activeModalWidget();assert isinstance(dialog,QInputDialog)
        field=dialog.findChild(QPlainTextEdit);assert field is not None
        QTest.keyClicks(field,reason);capture(dialog,group,'02_explicit_reason_prompt');seen.append(dialog.labelText())
        QTest.mouseClick(dialog.findChild(QDialogButtonBox).button(QDialogButtonBox.Ok),Qt.LeftButton)
    QTimer.singleShot(0,fill);return seen


def test_exact_conflict_guide_and_context():
    from qt_app.help_content import SECTION_HELP
    from qt_app.learning_help_search import LEARNING_CONTEXT_TOPICS
    d=json.loads(Path('resources/learning/bundled_topics.json').read_bytes());t=next(t for t in d['topics'] if t['topic_id']=='learning:conflict-review')
    assert t['body']==SECTION_HELP['conflict-review'] and LEARNING_CONTEXT_TOPICS['conflict-review']==t['topic_id']
    for word in ['per-image exception','canonical rule','Correct Image Facts','Review Saved Changes','5,000','Previous and Next','Save Note','deliberately retry','blind Undo']:assert word in t['body']


@pytest.mark.parametrize('theme',['dark','light'])
def test_visible_reading_returns_to_exact_finding_and_rule_handoff(qt_test_scope,library,tmp_path,monkeypatch,theme):
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app,theme,False);d,service,ui,host=make(qt_test_scope,tmp_path,monkeypatch);group=theme+'-reading'
    assert not service.calls and not d.entries;capture(d,group,'01_explicit_unscanned_scope');build(d);before=state(d)
    d.activateWindow();d.queue.setFocus();QTest.keyClick(d,Qt.Key_F1);wait_for(lambda:d.help_button._help_dialog is not None);capture(d.help_button._help_dialog,group,'02_exact_conflict_guide')
    g,l=reading(d,library);reader=l._reader;assert l._context=='conflict-review'
    QTest.keyClick(reader.guide,Qt.Key_F,Qt.ControlModifier);QTest.keyClicks(reader.find_text,'per-image exception');QTest.keyClick(reader.find_text,Qt.Key_Return)
    assert 'Match ' in reader.find_status.text();capture(reader,group,'03_find_authority_boundary')
    QTest.mouseClick(next(b for b in reader.findChildren(QPushButton) if b.accessibleName()=='Return to Learning Library'),Qt.LeftButton);l.close();g.close()
    assert state(d)==before and len(service.calls)==1
    assert '1 finding(s) in this queue' in d.image_context.text() and 'per page' not in d.image_context.text()
    calls=[];d.open_automation.connect(lambda route,payload:calls.append((d.result(),d.isVisible(),route,payload)))
    capture(d,group,'04_retained_finding');QTimer.singleShot(0,lambda:QTest.mouseClick(d.rule_button,Qt.LeftButton))
    assert d.exec()==QDialog.Accepted
    assert calls==[(QDialog.Accepted,False,'conflicts.guided_checks',{'relationship_id':'rating.contrary','rule_id':'legacy-rating','origin':'review_center','open_editor':True})]
    d.open_rule();d.accept();qt_test_scope.settle();assert len(calls)==1


@pytest.mark.parametrize('theme',['dark','light'])
def test_visible_reasoned_decisions_keep_rule_authority(qt_test_scope,library,tmp_path,monkeypatch,theme):
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app,theme,False);d,service,ui,host=make(qt_test_scope,tmp_path,monkeypatch);build(d);group=theme+'-decisions'
    original=d.conflicts.rules;capture(d,group,'01_reviewed_finding')
    seen=prompt_answer(qt_test_scope,'Generated reviewed exception reason',group);QTest.mouseClick(d.valid_button,Qt.LeftButton)
    assert seen and service.calls[-1][0]=='accepted' and service.calls[-1][2]=='Generated reviewed exception reason'
    assert d.conflicts.rules==original and not d.entries;capture(d,group,'03_known_generated_decision')
    QTest.mouseClick(d.include_accepted,Qt.LeftButton);build(d);assert d.current_entry().accepted and d.reopen_button.isVisible()
    monkeypatch.setattr(ui.QMessageBox,'question',lambda *a,**k:ui.QMessageBox.Yes);QTest.mouseClick(d.reopen_button,Qt.LeftButton);assert service.calls[-1][0]=='reopened'
    build(d);g,l=reading(d,library);l._reader.close();QTest.mouseClick(l.notes_button,Qt.LeftButton);assert l.note.isVisible();QTest.keyClicks(l.note,'Generated note:review facts and rule authority separately.')
    capture(l,group,'04_visible_private_reading_note');monkeypatch.setattr(QMessageBox,'warning',lambda *a,**k:QMessageBox.Cancel)
    before=state(d);count=len(service.calls);QTest.mouseClick(d.valid_button,Qt.LeftButton);assert len(service.calls)==count and state(d)==before
    settle(g,l);seen=prompt_answer(qt_test_scope,'Generated later review note',group+'-defer');QTest.mouseClick(d.defer_button,Qt.LeftButton)
    assert seen and service.calls[-1][0]=='deferred' and d.conflicts.rules==original
    capture(d,group,'05_explicit_defer_result')


@pytest.mark.parametrize('route',['scan','accept','defer','reopen','editor','dataset','rule','history','done','reject','close'])
def test_note_refuses_effects_before_prompt_capture_or_navigation(qt_test_scope,library,tmp_path,monkeypatch,route):
    d,service,ui,host=make(qt_test_scope,tmp_path,monkeypatch);build(d)
    if route=='reopen':
        service.entries=[replace(e,accepted=True) for e in service.entries];d.entries=list(service.entries);d._refresh_queue_rows();d._show_current()
    g,l=reading(d,library);l._reader.close();l.note.setPlainText('Generated held reading note')
    monkeypatch.setattr(QMessageBox,'warning',lambda *a,**k:QMessageBox.Cancel)
    prompts=[];monkeypatch.setattr(ui.QInputDialog,'getMultiLineText',lambda *a,**k:prompts.append(a) or ('generated',True))
    monkeypatch.setattr(ui.QMessageBox,'question',lambda *a,**k:prompts.append(a) or ui.QMessageBox.Yes)
    effects=[];d.edit_image_data.connect(lambda *a:effects.append(a));d.open_dataset_image.connect(lambda *a:effects.append(a));d.open_automation.connect(lambda *a:effects.append(a))
    d._history_operation_factory=lambda *a:effects.append(('capture',a)) or NS(operation_id='d'*32)
    d._history_target=((d.entries[0].image,),'d'*32);d._history_opener=lambda *a:effects.append(('history',a)) or object()
    before=state(d);count=len(service.calls)
    action={'scan':d.start_scan,'accept':d.accept_exception,'defer':d.defer_current,'reopen':d.reopen_exception,'editor':d.correct_image_facts,'dataset':d.open_dataset,'rule':d.open_rule,'history':d.undo_last,'done':lambda:d.done(QDialog.Accepted),'reject':d.reject,'close':d.close}[route]
    action();qt_test_scope.settle();assert not prompts and not effects and len(service.calls)==count and state(d)==before and not d._completion_sent and d.isVisible()
    settle(g,l);qt_test_scope.settle();assert not prompts and not effects and len(service.calls)==count
    action()
    if route in ['accept','defer','reopen']:
        wait_for(lambda:d._scan_task is None);assert len(service.calls)==count+1 and len(prompts)==1 and effects[0][0]=='capture'
    elif route=='scan':wait_for(lambda:d._scan_task is None);assert len(service.calls)==count+1
    elif route in ['editor','dataset','rule','history']:assert len(effects)==1
    else:assert d._completion_sent
    d.reject();assert d._completion_sent


@pytest.mark.parametrize('kind',['scan','save'])
@pytest.mark.parametrize('close_route',['parent','close','done-rejected'])
def test_busy_close_and_parent_hold_retain_worker_and_reading(qt_test_scope,library,tmp_path,monkeypatch,kind,close_route):
    import qt_app.review_page as parent
    from unittest.mock import Mock
    d,service,ui,host=make(qt_test_scope,tmp_path,monkeypatch,two=kind=='save');build(d);queued=[];d.pool=NS(start=queued.append)
    if kind=='save':QTest.mouseClick(d.queue.viewport(),Qt.LeftButton,Qt.ControlModifier,pos=d.queue.visualItemRect(d.queue.topLevelItem(1)).center());assert len(d.selected_entries())==2
    if kind=='save':d._history_operation_factory=lambda images:NS(operation_id='e'*32);d._apply(lambda entries,**options:service.defer_many(entries,'generated retained result',**options))
    else:d.start_scan()
    task=d._scan_task;assert task is queued[0]
    d.accept();d.done(QDialog.Accepted);assert d._scan_task is task and not task.is_cancelled() and not d._completion_sent
    g,l=reading(d,library);l._reader.close();l.note.setPlainText('Generated reading keeps parent alive');monkeypatch.setattr(QMessageBox,'warning',lambda *a,**k:QMessageBox.Cancel)
    notices=[];page=NS(_scan_task=None,_scan_kind='',_conflict_dialogs=[d],_guided_dialogs=[],_history_dialogs=[],background_work_finished=NS(emit=lambda:notices.append(True)))
    page.has_active_background_work=lambda:parent.ReviewCenterPage.has_active_background_work(page)
    page._emit_background_work_finished_if_idle=lambda:parent.ReviewCenterPage._emit_background_work_finished_if_idle(page)
    d.background_work_finished.connect(page._emit_background_work_finished_if_idle)
    if close_route=='close':assert not d.close()
    elif close_route=='done-rejected':d.done(QDialog.Rejected)
    assert page.has_active_background_work() and parent.ReviewCenterPage.request_background_shutdown(page)
    assert task.is_cancelled() and not d._completion_sent and d.isVisible()
    task.run();wait_for(lambda:d._scan_task is None)
    assert d.isVisible() and not d._completion_sent and page.has_active_background_work() and not notices
    if kind=='save':assert d._history_target[1]=='e'*32 and len(d._history_target[0])==2 and len(d._pending_history_images)==1 and d.undo.isEnabled() and 'Saved 1' in d.status.text()
    settle(g,l);wait_for(lambda:not page.has_active_background_work());wait_for(lambda:bool(notices));d.reject();assert d._completion_sent


def test_saved_history_failure_keeps_exact_target_for_deliberate_retry(qt_test_scope,monkeypatch,tmp_path):
    d,service,ui,host=make(qt_test_scope,tmp_path,monkeypatch);build(d);target=((d.entries[0].image,),'e'*32);d._history_target=target
    opened=[]
    def failed(*args):opened.append(args);raise RuntimeError('Generated history unavailable')
    d._history_opener=failed;d.undo_last();assert opened==[target] and d._history_target==target and not d._completion_sent
    d._history_opener=lambda *args:opened.append(args) or object();d.undo_last();assert opened==[target,target] and d._completion_sent


@pytest.mark.parametrize('theme',['dark','light'])
def test_visible_readonly_and_stale_scope_preserve_queue_authority(qt_test_scope,library,tmp_path,monkeypatch,theme):
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app,theme,False);first=tmp_path/'readonly';first.mkdir();d,service,ui,host=make(qt_test_scope,first,monkeypatch,readonly=True);build(d)
    assert not d.valid_button.isEnabled() and not d.defer_button.isEnabled() and 'read-only' in d.decision_history.text()
    qt_test_scope.settle();assert d.decision_history.heightForWidth(d.decision_history.width())<=d.decision_history_scroll.viewport().height()
    capture(d,theme+'-blocked','01_read_only_finding');d.close()
    second=tmp_path/'stale';second.mkdir();d,service,ui,host=make(qt_test_scope,second,monkeypatch,stale=True)
    assert d.rule.currentData()=='__stale_rule__' and not d.build_queue.isEnabled() and not service.calls
    capture(d,theme+'-blocked','02_unavailable_requested_rule');g,l=reading(d,library);l._reader.close();settle(g,l);assert not service.calls


@pytest.mark.parametrize('theme',['dark','light'])
def test_long_saved_reason_is_literal_and_scrollable(qt_test_scope,library,tmp_path,monkeypatch,theme):
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app,theme,False)
    d,service,ui,host=make(qt_test_scope,tmp_path,monkeypatch);build(d)
    reason='<b>Generated literal evidence</b>\n'+('\n'.join('Generated reviewed reason line '+str(i) for i in range(35)))
    d.entries=[replace(d.entries[0],accepted=True,accepted_reason=reason)];d._refresh_queue_rows();d._show_current();qt_test_scope.settle()
    assert reason in d.decision_history.text() and d.decision_history.textFormat()==Qt.PlainText
    scrollbar=d.decision_history_scroll.verticalScrollBar();assert scrollbar.maximum()>0
    capture(d,theme+'-long-reason','01_literal_saved_reason')
    scrollbar.setFocus();QTest.keyClick(scrollbar,Qt.Key_End);assert scrollbar.value()==scrollbar.maximum()
    capture(d,theme+'-long-reason','02_end_of_saved_reason')


@pytest.mark.parametrize('theme',['dark','light'])
def test_delayed_guide_search_refuses_navigation_without_replay(qt_test_scope,library,tmp_path,monkeypatch,theme):
    from qt_app.theme import apply_theme
    from core.learning_help_catalog import help_guide_topics
    import qt_app.learning_help_search as helper
    apply_theme(qt_test_scope.app,theme,False);d,service,ui,host=make(qt_test_scope,tmp_path,monkeypatch);build(d);calls=[];d.open_automation.connect(lambda *a:calls.append(a));g,l=reading(d,library);l._reader.close();l.close()
    entered,release=Event(),Event();topics=help_guide_topics([('generated:conflicts','Generated conflicts','## Conflicts\n\nReview exact authority.','synthetic:G33A')])
    def held(*a,**k):entered.set();assert release.wait(10);assert not k['should_continue']();raise InterruptedError('Generated guide-search return')
    monkeypatch.setattr(helper,'bundled_help_topics',lambda:topics);monkeypatch.setattr(helper,'search_help_guides',held)
    QTest.mouseClick(next(b for b in g.findChildren(QPushButton) if b.accessibleName()=='Search all local Help guides'),Qt.LeftButton);search=g._learning_search_dialog
    try:
        QTest.keyClicks(search.query,'Conflicts');QTest.keyClick(search.query,Qt.Key_Return);wait_for(entered.is_set);QTest.qWait(1100)
        assert search.activity.active and 'Elapsed 1' in search.activity_scope.text();capture(search,theme+'-search','01_delayed_help_search')
        before=state(d);QTest.mouseClick(d.rule_button,Qt.LeftButton);assert not calls and not d._completion_sent and state(d)==before
        release.set();wait_for(lambda:not isValid(search) or not search.isVisible());assert not calls;capture(d,theme+'-search','02_no_navigation_replay')
        g.close();QTest.mouseClick(d.rule_button,Qt.LeftButton);assert len(calls)==1 and d.result()==QDialog.Accepted
    finally:
        release.set()
        if isValid(search):wait_for(lambda:search._task is None)
