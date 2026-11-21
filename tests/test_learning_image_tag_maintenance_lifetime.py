"""Generated source maintenance ownership; no Dataset/Root or native writer."""
from pathlib import Path
from threading import Event
from types import SimpleNamespace as NS
import pytest
from PySide6.QtCore import QObject,Qt,Signal,QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog,QMainWindow,QPushButton,QMessageBox
from shiboken6 import isValid
from core.image_identity_correction import (
    ImageIdentityCorrectionItem,ImageIdentityCorrectionPreview,
    ImageIdentityCorrectionApplyResult,ImageIdentityCorrectionApplyItem,
)
from test_learning_focused_help_ui import library,wait_for,capture
from test_learning_rule_intent_ui import reading


class Store:
    def __init__(self,*a):self.calls=[]
    def load(self):return NS(recovery_available=False)
    def record_identity_recovery(self,value):return self.load()
    def record_identity_apply(self,*a,**k):self.calls.append(('apply',a,k))
    def record_identity_audit(self,*a):self.calls.append(('audit',a))


class Signals(QObject):
    complete=Signal(object)
    progress=Signal(int,int,str)
    cancelled=Signal()
    failed=Signal(str)


class Task:
    def __init__(self,*a,**k):self.signals=Signals();self.cancel_calls=0
    def cancel(self):self.cancel_calls+=1


class Reading(QDialog):
    def __init__(self,parent,marker='collectigenLearningLibraryOwner'):
        super().__init__(parent);self.setProperty(marker,True)
        self.refuse=True;self.attempts=0;self.show()
    def closeEvent(self,e):
        self.attempts+=1
        if self.refuse:e.ignore()
        else:super().closeEvent(e)


@pytest.fixture
def owner(qt_test_scope,monkeypatch,tmp_path):
    import qt_app.image_identity_correction_widget as ui
    from qt_app.dataset_page import _ImageTagMaintenanceDialog
    monkeypatch.setattr(ui,'DownstreamUpdateStore',Store)
    monkeypatch.setattr(ui,'USER_DATA_DIR',tmp_path/'generated-user')
    monkeypatch.setattr(ui,'CancelableProgressCallTask',Task)
    monkeypatch.setattr(ui.QMessageBox,'information',lambda *a,**k:None)
    # The wrapper imports the same FooterMessageBox. No native prompts/writes.
    monkeypatch.setattr(ui,'capture_operation',lambda *a,**k:None)
    calls=[];tasks=[]
    state=NS(settings=NS(),knowledge=NS(removed_tag_ids=set(),tags={},resolve_tag_id=lambda x:x),
             dataset=NS(roots=('generated-library',),index=NS(all_records=lambda:())),
             begin_long_operation=lambda *a,**k:(calls.append('begin') or True,''),
             finish_long_operation=lambda *a:calls.append('finish'),
             request_long_operation_cancel=lambda *a:calls.append('cancel'),
             update_long_operation=lambda *a:None)
    w=ui.ImageIdentityCorrectionWidget(state,matching_service=NS())
    w.pool=NS(start=tasks.append)
    d=_ImageTagMaintenanceDialog(w);qt_test_scope.show(d,size=(1180,760))
    yield NS(w=w,d=d,ui=ui,calls=calls,tasks=tasks,scope=qt_test_scope)
    if not isValid(w):
        d.correction=NS(settle_learning_reading=lambda:True,has_active_background_work=lambda:False)
        d.reject()
        return
    w._matching_task=None;w._matching_audit_pending=False;w._matching_audit_retry.stop()
    for root in w._learning_reading_roots():
        for child in root.findChildren(Reading):child.refuse=False;child.close()
    w.settle_learning_reading();d.reject()


def preview(w):
    item=ImageIdentityCorrectionItem(Path('generated.png'),'generated','will_change',message='Exact generated link')
    w._matching_preview=ImageIdentityCorrectionPreview(1,1,[item],checked_count=1)
    w._matching_by_path={str(item.image):item};w._matching_selected={str(item.image)}
    w._history_correction_target=((item.image,),'generated-operation')
    w._matching_scope={'origin':'tag_encyclopedia','label':'Generated exact scope'}
    w._render_matching_preview();w._update_matching_undo_state()
    return item


def add_help(w):
    from qt_app.components import ContextHelpButton
    w.help_button=ContextHelpButton('Generated maintenance prerequisite',
        '## Generated reading\n\nOwnership fixture only; no maintenance guide.',
        w,learning_context='dataset',focus_scope=w)
    w.layout().addWidget(w.help_button)


@pytest.mark.parametrize('marker',['collectigenLearningLibraryOwner','collectigenLearningSearchOwner'])
@pytest.mark.parametrize('route',['accept','done','reject','close','escape'])
def test_wrapper_refuses_reading_then_requires_deliberate_close(owner,marker,route):
    w,d=owner.w,owner.d;preview(w);child=Reading(w,marker)
    snapshot=(w._matching_preview,set(w._matching_selected),dict(w._matching_scope),w._history_correction_target)
    results=[];d.finished.connect(results.append)
    for _ in range(3):assert w.has_active_background_work()
    if route=='done':d.done(QDialog.Accepted)
    elif route=='escape':QTest.keyClick(d,Qt.Key_Escape)
    else:getattr(d,route)()
    assert child.attempts and d.isVisible() and not results and not w._shutdown_requested
    assert snapshot==(w._matching_preview,w._matching_selected,w._matching_scope,w._history_correction_target)
    child.refuse=False;child.close();wait_for(lambda:not w.has_active_background_work())
    assert not results and d.isVisible()
    d.reject();assert len(results)==1 and not w._shutdown_requested


@pytest.mark.parametrize('route',['open_scope','apply','removed','edit','encyclopedia','history','check'])
def test_refusal_precedes_every_new_external_effect(owner,monkeypatch,route):
    w,ui=owner.w,owner.ui;preview(w);w._matching_removed_ids=('generated-removed',)
    child=Reading(w);calls=[]
    monkeypatch.setattr(ui,'capture_operation',lambda *a,**k:calls.append('capture'))
    monkeypatch.setattr(ui,'open_history',lambda *a,**k:calls.append('history'))
    monkeypatch.setattr(ui,'RemovedVocabularyDialog',lambda *a,**k:calls.append('removed'))
    monkeypatch.setattr(ui.QMessageBox,'question',lambda *a,**k:calls.append('question'))
    w.edit_image_data.connect(lambda *a:calls.append('edit'))
    w.open_tag_encyclopedia.connect(lambda *a:calls.append('return'))
    original=w._matching_scope.copy()
    action={'open_scope':lambda:w.open_scope({'label':'replacement'}),
            'apply':w.apply_matching_corrections,'removed':w._review_matching_removed_tags,
            'edit':w._edit_matching_image,'encyclopedia':w._return_from_matching_images,
            'history':w.undo_matching_correction,'check':w.matching_audit_button.click}[route]
    action();assert not calls and not owner.tasks and not owner.calls
    assert w._matching_scope==original and not w._matching_audit_pending
    child.refuse=False;child.close();QTest.qWait(25)
    assert not calls and not owner.tasks and not w._matching_audit_pending


def test_confirmation_reentry_refuses_apply_before_native_dispatch(owner,monkeypatch):
    w,ui=owner.w,owner.ui;preview(w);captures=[];created=[]
    monkeypatch.setattr(ui,'capture_operation',lambda *a,**k:captures.append(a) or None)
    def confirm(*a,**k):created.append(Reading(w));return ui.QMessageBox.Yes
    monkeypatch.setattr(ui.QMessageBox,'question',confirm)
    w.apply_matching_corrections();assert len(captures)==1 and not owner.tasks
    assert not w._matching_busy and w._history_correction_target[1]=='generated-operation'
    created[0].refuse=False;created[0].close();QTest.qWait(25)
    assert not owner.tasks  # Explicit retry only, with a fresh capture/confirmation.


def test_visible_check_single_dispatch_and_authorized_retry_survives_reading(owner):
    w=owner.w;w.matching_audit_button.click();assert len(owner.tasks)==1
    w._matching_task=None;w._matching_set_busy(False);owner.tasks.clear()
    allow=[False];w.state.begin_long_operation=lambda *a,**k:(allow[0],'generated busy')
    w.matching_audit_button.click();assert w._matching_audit_pending and w._matching_audit_retry.isActive()
    child=Reading(w);allow[0]=True
    # Existing internal retry deliberately does not settle a later reader.
    w.audit_matching_images();assert len(owner.tasks)==1 and child.attempts==0
    assert child.isVisible() and not w._matching_audit_pending


@pytest.mark.parametrize('pending',[True,False])
def test_shutdown_cancels_native_before_reading_refuses_and_retains_drain(owner,pending):
    w=owner.w;task=Task();w._matching_task=task
    if pending:w._matching_audit_pending=True;w._matching_audit_retry.start(500)
    child=Reading(w);notices=[];w.background_work_finished.connect(lambda:notices.append(w.has_active_background_work()))
    assert w.request_background_shutdown() and task.cancel_calls==1
    assert 'cancel' in owner.calls and not w._matching_audit_pending and not w._matching_audit_retry.isActive()
    assert child.attempts and w.has_active_background_work()
    w._matching_cancelled();assert w.has_active_background_work() and not notices
    child.refuse=False;child.close();wait_for(lambda:bool(notices))
    assert notices==[False] and not w.has_active_background_work()


def test_release_observers_refresh_controls_without_store_write_or_replay(owner):
    w=owner.w;preview(w);child=Reading(w);notices=[]
    w.background_work_finished.connect(lambda:notices.append(True))
    for _ in range(4):assert w.has_active_background_work()
    w._update_matching_apply_state();assert not w.matching_apply_button.isEnabled()
    before=list(w.downstream_updates.calls)
    child.refuse=False;child.close();wait_for(lambda:len(notices)==1)
    assert w.matching_apply_button.isEnabled() and w.matching_undo_button.isEnabled()
    assert w.downstream_updates.calls==before and not owner.tasks
    child.deleteLater();QTest.qWait(25);assert notices==[True]


def test_deferred_public_forwarder_preserves_preparation(owner):
    from qt_app.dataset_page import _DeferredImageIdentityCorrectionWidget
    # Bypass preparation ctor: the exact public forwarding/busy path is the subject.
    from PySide6.QtWidgets import QWidget
    d=_DeferredImageIdentityCorrectionWidget.__new__(_DeferredImageIdentityCorrectionWidget);QWidget.__init__(d)
    d._child=owner.w;d._task=None;child=Reading(owner.w)
    assert d.has_active_background_work() and not d.settle_learning_reading()
    child.refuse=False;child.close();assert d.settle_learning_reading()
    d._child=None;assert d.settle_learning_reading()
    task=Task();d._task=task;assert d.has_active_background_work() and d.settle_learning_reading()
    assert task.cancel_calls==0 and d._task is task;d._task=None;d.deleteLater()


@pytest.mark.parametrize('theme',['dark','light'])
def test_stock_window_sibling_library_refuses_close_and_releases_exact_owner(owner,library,monkeypatch,theme):
    from qt_app.theme import apply_theme
    apply_theme(owner.scope.app,theme,False)
    w,d=owner.w,owner.d;preview(w)
    # Create Help while embedded in a main window; later borrow the same widget.
    frame=QMainWindow();frame.setCentralWidget(w);owner.scope.show(frame,size=(1180,760))
    add_help(w);g,l=reading(w,library);assert g.parentWidget() is frame
    assert g not in w.findChildren(QDialog)
    if l._reader is not None:l._reader.close()
    l.note.setPlainText('Generated maintenance reading boundary note')
    d.layout().insertWidget(0,w);d.show();assert g.parentWidget() is frame
    unrelated=Reading(frame);monkeypatch.setattr(QMessageBox,'warning',lambda *a,**k:QMessageBox.Cancel)
    before=(w._matching_preview,set(w._matching_selected),w._history_correction_target)
    capture(l,theme+'-maintenance','01_note_refuses_close')
    assert not d.close() and d.isVisible() and l.isVisible() and unrelated.attempts==0
    assert before==(w._matching_preview,w._matching_selected,w._history_correction_target)
    QTest.mouseClick(l.save_note_button,Qt.LeftButton);wait_for(lambda:l._task is None and not l._note_dirty())
    l.close();g.close();wait_for(lambda:not w.has_active_background_work())
    wait_for(lambda:'Learning reading finished.' in w.matching_status.text())
    assert unrelated.isVisible() and unrelated.attempts==0
    capture(d,theme+'-maintenance','02_same_checked_scope_after_reading')
    history=[];monkeypatch.setattr(owner.ui,'open_history',lambda *a,**k:history.append((a,k)))
    QTest.mouseClick(w.matching_undo_button,Qt.LeftButton)
    assert len(history)==1 and history[0][1]['operation_target']=='generated-operation'
    d.reject();assert not w._shutdown_requested
    unrelated.refuse=False;unrelated.close();frame.close()


@pytest.mark.parametrize('theme',['dark','light'])
def test_real_delayed_search_drain_cancel_and_no_replay(owner,monkeypatch,theme):
    import qt_app.learning_help_search as helper
    from qt_app.theme import apply_theme
    apply_theme(owner.scope.app,theme,False)
    from core.learning_help_catalog import help_guide_topics
    w=owner.w;entered,release=Event(),Event()
    topics=help_guide_topics([('generated:maintenance','Generated maintenance','## Read\n\nReview.','synthetic:G36A')])
    def held(*a,**k):
        entered.set();assert release.wait(10);assert not k['should_continue']();raise InterruptedError('generated cancel')
    monkeypatch.setattr(helper,'search_help_guides',held)
    search=helper.LearningHelpSearchDialog(w,topics=topics);search.show();notices=[]
    w.background_work_finished.connect(lambda:notices.append(True))
    try:
        QTest.keyClicks(search.query,'maintenance');QTest.keyClick(search.query,Qt.Key_Return)
        wait_for(entered.is_set);assert w.has_active_background_work()
        QTest.qWait(160)
        assert search.activity.isVisible() and search.cancel_button.isEnabled()
        capture(search,theme+'-maintenance-search','01_delayed_local_search')
        assert w.request_background_shutdown() and w.has_active_background_work() and not owner.tasks
        capture(search,theme+'-maintenance-search','02_cancelling_retained_search')
        release.set();wait_for(lambda:not isValid(search) or not search.isVisible());wait_for(lambda:bool(notices))
        assert not w.has_active_background_work() and not owner.tasks and owner.d.isVisible()
        capture(owner.d,theme+'-maintenance-search','03_retained_owner_no_replay')
    finally:
        release.set()
        if isValid(search):wait_for(lambda:search._task is None)


def test_known_apply_result_and_exact_history_survive_reading(owner):
    w=owner.w;item=preview(w);w._history_apply_paths=(item.image,);child=Reading(w)
    result=ImageIdentityCorrectionApplyResult('generated-result',
        [ImageIdentityCorrectionApplyItem(item.image,'changed')],history_operation_id='generated-saved')
    w._matching_apply_ready(result)
    assert w._history_correction_target==((item.image,),'generated-saved')
    assert w._matching_audit_pending and child.attempts==0
    assert '1 changed' in w._matching_completion_summary
    w.cancel_matching_task();assert not w._matching_audit_pending and child.isVisible()
    assert w._history_correction_target[1]=='generated-saved'


def test_deliberate_retry_captures_and_dispatches_exact_checked_subset_once(owner,monkeypatch):
    w,ui=owner.w,owner.ui;item=preview(w);child=Reading(w);captured=[];confirmations=[]
    monkeypatch.setattr(ui,'capture_operation',lambda owner,paths,**k:captured.append(tuple(paths)))
    monkeypatch.setattr(ui.QMessageBox,'question',lambda *a,**k:confirmations.append(True) or ui.QMessageBox.Yes)
    w.apply_matching_corrections();assert not captured and not owner.tasks
    child.refuse=False;child.close();QTest.qWait(25);assert not owner.tasks
    w.apply_matching_corrections()
    assert captured==[(item.image,)] and confirmations==[True] and len(owner.tasks)==1
    assert w._history_apply_paths==(item.image,) and w._matching_task is owner.tasks[0]


def test_saved_removed_tag_result_retains_its_authorized_internal_followup(owner,monkeypatch):
    w,ui=owner.w,owner.ui;w._matching_removed_ids=('generated-removed',);readers=[]
    class Removed(QDialog):
        restored=Signal(object)
        def __init__(self,*a,**k):super().__init__(w)
        def exec(self):
            self.restored.emit(['generated-removed']);readers.append(Reading(w));return QDialog.Accepted
    monkeypatch.setattr(ui,'RemovedVocabularyDialog',Removed)
    changed=[];w.knowledge_changed.connect(lambda:changed.append(True))
    w._review_matching_removed_tags();assert changed==[True]
    wait_for(lambda:len(owner.tasks)==1)
    assert readers[0].isVisible() and readers[0].attempts==0


def test_queued_release_is_cancelled_when_its_owner_is_destroyed(owner):
    from PySide6.QtCore import QCoreApplication,QEvent
    w=owner.w;child=Reading(w);assert w.has_active_background_work()
    # Deliver finished, enqueue the coalesced release, then retire the QObject.
    child.refuse=False;child.close();QCoreApplication.sendPostedEvents(w,QEvent.MetaCall)
    assert w._reading_release_queued
    w.deleteLater();QCoreApplication.sendPostedEvents(w,QEvent.DeferredDelete)
    assert not isValid(w)
    QTest.qWait(25)  # A context-bound timer must not run against deleted C++ state.
