"""Comparison reading/completion protocol with synthetic readers and tasks only."""
from types import SimpleNamespace as NS

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog,QDialogButtonBox,QMessageBox

from core.training_evaluation import evaluation_cells
from test_learning_evaluation_outcomes_ui import comparison,start,terminal
from test_learning_focused_help_ui import capture
from test_learning_guided_review_completion_ui import guided_source_font


class Reading(QDialog):
    def __init__(self,parent,marker):
        super().__init__(parent);self.setProperty(marker,True);self.refuse=True;self.show()
    def closeEvent(self,event):
        if self.refuse:event.ignore()
        else:super().closeEvent(event)


@pytest.fixture
def owner(comparison):
    o=comparison;o.readers=[];o.ready=[];o.d.editorCloseReady.connect(lambda:o.ready.append(True))
    yield o
    for reader in o.readers:reader.refuse=False;reader.close()


def read(o,marker='collectigenLearningLibraryOwner'):
    r=Reading(o.d,marker);o.readers.append(r);return r


def finish(o,route):
    if route=='reject':o.d.reject()
    elif route=='accept':o.d.accept()
    elif route=='other':o.d.done(77)
    elif route=='close':o.d.close()
    elif route=='escape':QTest.keyClick(o.d,Qt.Key_Escape)
    elif route=='shell':o.d.request_shell_close()
    else:QTest.mouseClick(o.d.findChild(QDialogButtonBox).button(QDialogButtonBox.Close),Qt.LeftButton)


@pytest.mark.parametrize('marker',['collectigenLearningLibraryOwner','collectigenLearningSearchOwner'])
@pytest.mark.parametrize('route',['reject','accept','other','close','escape','button','shell'])
def test_idle_reading_refuses_all_results_until_explicit_retry(owner,marker,route):
    o=owner;r=read(o,marker);finish(o,route)
    assert not o.finished and not o.cancelled and not o.ready and not o.d._closing
    assert o.d.has_refused_shell_close() and o.d.isVisible()
    r.refuse=False;r.close();o.scope.settle(2);assert not o.finished
    finish(o,route);assert len(o.finished)==1 and not o.d.isVisible()
    assert o.ready==([True] if route=='shell' else [])
    finish(o,route);assert len(o.finished)==1


@pytest.mark.parametrize('marker',['collectigenLearningLibraryOwner','collectigenLearningSearchOwner'])
@pytest.mark.parametrize('route',['reject','accept','other','close','escape','button','shell'])
def test_reading_precedes_task_cancel_or_result(owner,marker,route):
    o=owner;t=start(o,'batch');r=read(o,marker);finish(o,route)
    assert o.d._task is t and not o.cancelled and not o.finished and not o.d._closing
    r.refuse=False;r.close();finish(o,route)
    if route in ('accept','other'):
        assert o.d._task is t and not o.cancelled and not o.d._closing
        o.d.reject()
    assert o.cancelled==[t.job_id] and o.d._closing
    o.d.reject();assert o.cancelled==[t.job_id]
    terminal(t,'cancelled',None)
    assert o.finished==[0] and o.ready==([True] if route=='shell' else [])


@pytest.mark.parametrize('marker',['collectigenLearningLibraryOwner','collectigenLearningSearchOwner'])
@pytest.mark.parametrize('operation',['create','recover','observation','batch'])
@pytest.mark.parametrize('signal',['complete','failed','cancelled'])
def test_late_reading_abandons_close_without_losing_known_save(owner,marker,operation,signal):
    o=owner;t=start(o,operation);value=t.work(NS(cancel_requested=False))
    o.d.request_shell_close();r=read(o,marker);terminal(t,signal,value)
    assert not o.finished and not o.ready and o.d._task is None and not o.d._closing
    assert o.d._evaluation_outcomes[-1]['acknowledged']
    assert o.d._evaluation_outcomes[-1]['result'] is value and not o.routes
    r.refuse=False;r.close();o.scope.settle(2);assert not o.finished and not o.ready
    o.d.reject();assert o.finished==[0] and not o.ready
    for duplicate in ('complete','failed','cancelled'):terminal(t,duplicate,value)
    assert len(o.d._evaluation_outcomes)==1 and len(o.finished)==1


def dirty(o):
    o.d._loaded((o.session,o.path,'0'*64))
    key=evaluation_cells(o.session)[0].key
    row={'job_id':'gen-'+'1'*32,'sha256':'f'*64,'path':'D:/Synthetic/not-read.png'}
    o.d.results={key:[row]};o.d._select_keys([key]);o.d.notes.setText('Unsaved observation')
    o.patch.setattr(o.module,'matched_results',lambda *a,**kw:{key:[row]})
    o.d._update()


@pytest.mark.parametrize('marker',['collectigenLearningLibraryOwner','collectigenLearningSearchOwner'])
@pytest.mark.parametrize('choice',[QMessageBox.Save,QMessageBox.Discard,QMessageBox.Cancel])
def test_reading_precedes_dirty_observation_question_and_effects(owner,marker,choice):
    o=owner;dirty(o);asked=[]
    o.patch.setattr(QMessageBox,'question',lambda *a:(asked.append(True) or choice))
    r=read(o,marker);o.d.request_shell_close()
    assert not asked and not o.tasks and o.d.notes.text()=='Unsaved observation'
    assert not o.finished and not o.ready
    r.refuse=False;r.close();o.d.request_shell_close();assert asked==[True]
    if choice==QMessageBox.Save:
        assert len(o.tasks)==1 and not o.ready
        t=o.tasks[-1];terminal(t,'complete',t.work(NS(cancel_requested=False)))
        assert o.finished==[0] and o.ready==[True]
    elif choice==QMessageBox.Discard:assert o.finished==[0] and o.ready==[True]
    else:assert not o.finished and not o.ready and o.d.has_unsaved_changes()


@pytest.mark.parametrize('choice',[QMessageBox.Save,QMessageBox.Discard,QMessageBox.Cancel])
def test_reading_opened_inside_observation_question_preserves_draft(owner,choice):
    o=owner;dirty(o)
    o.patch.setattr(QMessageBox,'question',lambda *a:(read(o) and choice))
    o.d.request_shell_close()
    assert not o.tasks and not o.finished and not o.ready
    assert o.d.notes.text()=='Unsaved observation' and not o.d._closing


def test_changed_draft_during_observation_question_is_not_discarded(owner):
    o=owner;dirty(o)
    def choose(*a):o.d.notes.setText('Newer draft');return QMessageBox.Discard
    o.patch.setattr(QMessageBox,'question',choose);o.d.reject()
    assert o.d.notes.text()=='Newer draft' and not o.finished and not o.tasks


@pytest.mark.parametrize('synchronous',[False,True])
def test_save_then_shell_close_waits_for_successful_final_reading(owner,synchronous):
    o=owner;dirty(o);o.patch.setattr(QMessageBox,'question',lambda *a:QMessageBox.Save)
    def completed(task):terminal(task,'complete',task.work(NS(cancel_requested=False)))
    if synchronous:o.Task.on_start=completed
    o.d.request_shell_close()
    if not synchronous:
        assert not o.ready and not o.finished;completed(o.tasks[-1])
    assert o.ready==[True] and o.finished==[0]
    assert o.d._evaluation_outcomes[-1]['acknowledged']


def test_saved_observation_with_new_reading_cannot_emit_shell_ready(owner):
    o=owner;dirty(o);o.patch.setattr(QMessageBox,'question',lambda *a:QMessageBox.Save)
    o.d.request_shell_close();t=o.tasks[-1];value=t.work(NS(cancel_requested=False));r=read(o)
    terminal(t,'complete',value)
    assert not o.ready and not o.finished and not o.d.has_unsaved_changes()
    assert o.d._evaluation_outcomes[-1]['acknowledged']
    r.refuse=False;r.close();o.scope.settle(2);assert not o.ready
    o.d.request_shell_close();assert o.ready==[True] and o.finished==[0]


def test_read_only_result_is_not_projected_after_reading_refusal(owner):
    o=owner;o.d._open();t=o.tasks[-1];value=t.work(NS(cancel_requested=False));r=read(o)
    terminal(t,'complete',value)
    assert o.d.session is None and not o.d._evaluation_outcomes and o.d._task is None
    r.refuse=False;r.close();o.scope.settle(2);assert o.d.session is None
    o.d._open();t=o.tasks[-1];terminal(t,'complete',t.work(NS(cancel_requested=False)))
    assert o.d.session is o.session


def test_cancel_button_requires_reading_and_keeps_original_observer(owner):
    o=owner;t=start(o,'batch');r=read(o)
    QTest.mouseClick(o.d.cancel,Qt.LeftButton);assert not o.cancelled and o.d._task is t
    r.refuse=False;r.close();QTest.mouseClick(o.d.cancel,Qt.LeftButton)
    QTest.mouseClick(o.d.cancel,Qt.LeftButton)
    assert o.cancelled==[t.job_id] and o.d._task is t and not o.d._closing


def test_synchronous_cancel_completion_drains_once(owner):
    o=owner;t=start(o,'batch');value=t.work(NS(cancel_requested=False))
    o.d.jobs.cancel=lambda job:(o.cancelled.append(job),terminal(t,'complete',value))
    o.d.request_shell_close()
    assert o.finished==[0] and o.ready==[True] and not o.routes
    assert o.d._evaluation_outcomes[-1]['result'] is value


def test_reading_exception_and_reentrant_completion_fail_closed(owner):
    from qt_app import learning_help_search as learning
    o=owner;t=start(o,'batch')
    def fail(d):d.reject();raise RuntimeError('Synthetic reader failure')
    o.patch.setattr(learning,'close_learning_libraries',fail);o.d.reject()
    assert o.d._task is t and not o.cancelled and not o.finished and o.d.has_refused_shell_close()


def test_pure_shell_refusal_query_never_polls_reading(owner):
    from qt_app import learning_help_search as learning
    o=owner;calls=[]
    o.patch.setattr(learning,'close_learning_libraries',lambda d:(calls.append(True) or False))
    assert not o.d.confirm_shell_close()
    for _ in range(4):assert o.d.has_refused_shell_close()
    assert calls==[True] and not o.tasks and not o.cancelled


def test_new_reader_during_preflight_requires_fresh_explicit_request(owner):
    from qt_app import learning_help_search as learning
    o=owner;calls=[]
    def create(d):
        calls.append(True)
        if len(calls)==1:read(o)
        return True
    o.patch.setattr(learning,'close_learning_libraries',create)
    o.d.reject()
    assert not o.finished and o.d.has_refused_shell_close() and calls==[True]
    o.readers[-1].refuse=False;o.readers[-1].close()
    o.d.reject();assert o.finished==[0] and calls==[True,True]


def test_reentrant_observation_question_cannot_finish_or_cancel(owner):
    o=owner;dirty(o);asked=[]
    def choose(*a):
        asked.append(True);o.d.reject();o.d.request_shell_close();return QMessageBox.Cancel
    o.patch.setattr(QMessageBox,'question',choose);o.d.reject()
    assert asked==[True] and not o.tasks and not o.finished and not o.ready
    assert o.d.has_unsaved_changes() and not o.d._closing


def test_terminal_reader_exception_abandons_earlier_shell_close(owner):
    from qt_app import learning_help_search as learning
    o=owner;t=start(o,'batch');value=t.work(NS(cancel_requested=False));o.d.request_shell_close()
    o.patch.setattr(learning,'close_learning_libraries',lambda d:(_ for _ in ()).throw(RuntimeError('Synthetic reader failure')))
    terminal(t,'complete',value)
    assert not o.finished and not o.ready and not o.d._closing
    assert o.d._evaluation_outcomes[-1]['acknowledged'] and o.d._prepared_comparison is value


@pytest.mark.parametrize('theme',['light','dark'])
def test_visible_refusal_and_retained_late_save(owner,theme,guided_source_font):
    from qt_app.theme import apply_theme
    o=owner;apply_theme(o.scope.app,theme);t=start(o,'batch');value=t.work(NS(cancel_requested=False))
    o.d.request_shell_close();r=read(o);terminal(t,'cancelled',value)
    assert 'Returned saves and queues are retained' in o.d.status.text()
    capture(o.d,theme+'-comparison-reading','01_late_reading')
    r.refuse=False;r.close();o.d._queue_missing()
    o.d.reject();assert o.d._closing and o.d._task is not None
    capture(o.d,theme+'-comparison-reading','02_draining')
