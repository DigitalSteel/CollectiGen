"""G80 scope/receipt tests over inert jobs and synthetic facts; no image IO."""
from pathlib import Path
from types import SimpleNamespace as NS

import pytest
from PySide6.QtCore import Qt, QSignalBlocker
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog, QTreeWidgetItem, QPushButton
from shiboken6 import delete, isValid

from test_learning_focused_help_ui import wait_for, library, capture
from test_learning_guided_review_completion_ui import guided_source_font


@pytest.mark.parametrize('theme',['light','dark'])
def test_original_review_exact_help_f1_offline_find_and_return(owner,library,guided_source_font,theme):
    from qt_app.theme import apply_theme
    o=owner;d=o.d;apply_theme(o.scope.app,theme)
    context='image-tag-batch' if o.kind=='batch' else 'image-tag-removal'
    group=theme+'-'+context
    before=(d.preview,d.images,tuple(o.calls))
    capture(d,group,'01_original_synthetic_review')
    d.activateWindow();d.help_button.setFocus();wait_for(d.help_button.hasFocus)
    QTest.keyClick(d.help_button,Qt.Key_F1)
    wait_for(lambda:d.help_button._help_dialog is not None)
    guide=d.help_button._help_dialog
    capture(guide,group,'02_exact_f1_guide')
    QTest.mouseClick(next(b for b in guide.findChildren(QPushButton)
                         if b.accessibleName()=='Open offline Learning Library'),Qt.LeftButton)
    wait_for(lambda:library[1] and library[1][-1]._task is None and library[1][-1]._reader is not None)
    lib=library[1][-1];reader=lib._reader
    assert lib._context==context and lib._current.topic.topic_id=='learning:'+context
    capture(reader,group,'03_exact_offline_article')
    QTest.keyClick(reader.guide,Qt.Key_F,Qt.ControlModifier)
    QTest.keyClicks(reader.find_text,'Cancel Safely');QTest.keyClick(reader.find_text,Qt.Key_Return)
    assert reader.guide.textCursor().hasSelection()
    capture(reader,group,'04_article_find')
    QTest.mouseClick(next(b for b in reader.findChildren(QPushButton) if 'Return' in b.text()),Qt.LeftButton)
    lib.close();guide.close();o.scope.settle(2)
    assert d.isVisible() and (d.preview,d.images,tuple(o.calls))==before and not o.history
    capture(d,group,'05_explicit_return_preserves_review')


class Scope:
    """A controlled test seam, never evidence of physical/native retirement."""
    def __init__(self):self.drained = False;self.paused = False
    def pause_admission(self):self.paused = True
    def physically_drained(self):return self.drained


class Manager:
    def __init__(self):self.scopes = [];self.submissions = [];self.cancels = [];self.scope_error = None
    def create_execution_scope(self):
        if self.scope_error is not None:raise self.scope_error
        scope = Scope();self.scopes.append(scope);return scope
    def submit_observed(self, name, worker, listener, *, progress_listener, execution_scope, **kwargs):
        job = NS(id="synthetic-job-" + str(len(self.submissions)), state="queued",
            cancel_requested=False, result=None, error="", admission_unconfirmed=False,
            current=0, total=0, message="")
        def update(current, total, message):
            job.current, job.total, job.message = current, total, message
            progress_listener(job)
        job.update = update
        self.submissions.append(NS(job=job, worker=worker, listener=listener, scope=execution_scope))
        return job, "synthetic-observer"
    def cancel(self, job_id):
        self.cancels.append(job_id)
        next(row.job for row in self.submissions if row.job.id == job_id).cancel_requested = True
    def finish(self, index=-1, *, terminal="complete", drained=True, execute=True):
        row = self.submissions[index]
        if execute:
            row.job.state = "running"
            try:row.job.result = row.worker(row.job)
            except BaseException as error:
                row.job.error = str(error)
                terminal = "failed"
        row.job.state = terminal
        row.scope.drained = drained
        row.listener(row.job)
        return row


class Reading(QDialog):
    def __init__(self, parent, callback=None):
        super().__init__(parent);self.setProperty("collectigenLearningLibraryOwner", True)
        self.refuse, self.callback = True, callback;self.show()
    def closeEvent(self, event):
        if self.refuse:event.ignore();return
        callback, self.callback = self.callback, None
        if callback is not None:callback()
        super().closeEvent(event)


@pytest.fixture(params=["batch", "removal"])
def owner(request, qt_test_scope):
    from qt_app.image_tag_batch_dialog import ImageTagBatchDialog
    from qt_app.image_tag_removal_dialog import ImageTagRemovalDialog
    kind = request.param
    image = Path("synthetic-unread-image.png")
    manager = Manager();calls = [];history_calls = []
    related = NS(key="synthetic-related", display="Synthetic related fact", relationship="Synthetic relation",
        path="Synthetic path", scope="Selected images", source="synthetic-only",
        eligible_images=1, blocked_images=0, conflict_images=0)
    if kind == "batch":
        preview = NS(primary_tag_id="synthetic-tag", primary_display="Synthetic Tag", images=(),
            related=(related,), will_add=1, already_present=0, conflicts=0, unavailable_or_stale=0,
            failed=0, actionable=1, cancelled=False)
        item = NS(image=image, status="changed", error="", added_tags=("Synthetic Tag",),
            skipped_related_conflicts=(), version_id="synthetic-version")
        result = NS(operation_id="synthetic-operation", history_operation_id="synthetic-history",
            items=(item,), changed=1, already_present=0, conflicts_skipped=0, stale=0,
            failed=0, not_processed=0, cancelled=True, history_interrupted=False)
    else:
        item = NS(image=image, status="will_remove", values=("Synthetic Tag",), error="")
        preview = NS(targets=(NS(display="Synthetic Tag", stable_id="synthetic-tag"),), items=(item,),
            ready=True, cancelled=False, will_remove=1, already_absent=0, unavailable=0, failed=0)
        result_item = NS(image=image, status="changed", removed_values=("Synthetic Tag",), error="")
        result = NS(operation_id="synthetic-operation", history_operation_id="synthetic-history",
            items=(result_item,), changed=1, already_absent=0, failed=0, not_processed=0,
            cancelled=False, history_interrupted=False, complete=True)
    state = NS(result=result, error=None)
    def check(*args, **kwargs):calls.append("preview");return preview
    def apply(*args, **kwargs):
        calls.append("apply")
        assert kwargs["history_operation"].operation_id == "synthetic-history"
        if state.error is not None:raise state.error
        return state.result
    def history(images):history_calls.append(tuple(images));return NS(operation_id="synthetic-history")
    service = NS(preview=check, apply=apply)
    cls = ImageTagBatchDialog if kind == "batch" else ImageTagRemovalDialog
    tag = "synthetic-tag" if kind == "batch" else ("synthetic-tag",)
    d = cls(service, (image,), tag, manager=manager, history_operation_factory=history)
    finished, background = [], []
    d.finished.connect(finished.append)
    if kind == "removal":d.background_work_finished.connect(lambda:background.append(True))
    qt_test_scope.show(d, size=(960, 700))
    wait_for(lambda:len(manager.submissions) == 1)
    attempt = d._active_attempt
    manager.finish();attempt.poll();qt_test_scope.settle(2)
    assert d.preview is preview and not d._work_pending()
    calls.clear();background.clear()
    yield NS(d=d, manager=manager, kind=kind, calls=calls, history=history_calls,
        preview=preview, state=state, finished=finished, background=background, scope=qt_test_scope)
    for reader in d.findChildren(Reading):reader.callback = None;reader.refuse = False;reader.close()
    for attempt in d._attempts:
        attempt.timer.stop()
        attempt.scope.drained = True
    # Synthetic cleanup does not establish a production completion route.
    QDialog.done(d, QDialog.Rejected)


def test_actual_retained_return_waits_for_scope_even_with_cancelled_terminal(owner):
    o = owner;d = o.d
    d._apply();attempt = d._active_attempt
    assert o.history and not o.calls
    reader = Reading(d)
    row = o.manager.finish(terminal="cancelled", drained=False)
    attempt.poll()
    assert attempt.receipt["returned"] and attempt.receipt["value"] is o.state.result
    assert d.result is None and d._task is attempt.task and not o.background
    row.scope.drained = True;attempt.poll();o.scope.settle(2)
    assert d.result is o.state.result and d._task is None
    assert d.changed_paths() == (Path("synthetic-unread-image.png"),)
    assert d.isVisible() and not o.finished and not o.background
    reader.refuse = False;reader.close();o.scope.settle(2)
    assert not o.finished and not o.background and o.calls == ["apply"]
    if o.kind == "removal":
        assert d.cancel_button.text() == "Finish Removal"
        QTest.mouseClick(d.cancel_button, Qt.LeftButton)
        assert o.finished == [QDialog.Accepted] and o.background == [True]
    else:d.reject();assert o.finished == [QDialog.Rejected]
    assert o.calls == ["apply"]


@pytest.mark.parametrize("case", ["write-error", "no-return", "presentation-error"])
def test_missing_or_undisplayed_write_outcome_keeps_original_custody(owner, case):
    d = owner.d
    if case == "write-error":owner.state.error = RuntimeError("Synthetic interrupted write acknowledgement")
    if case == "presentation-error":owner.state.result = object()
    d._apply();attempt = d._active_attempt
    owner.manager.finish(terminal="cancelled", execute=case != "no-return")
    owner.scope.settle(2)
    attempt.poll()
    assert d._return_hold is attempt and d.has_active_background_work()
    assert attempt in d._attempts and not owner.finished and not owner.background
    before = len(owner.history), len(owner.manager.submissions)
    d._apply();d.reject()
    assert (len(owner.history), len(owner.manager.submissions)) == before
    assert d.isVisible() and not owner.finished
    if case == "write-error":assert attempt.receipt["error"] is owner.state.error


@pytest.mark.parametrize("invalid", ["missing", "surface", "scope"])
def test_manager_refusal_precedes_history_factory_and_does_not_hold_idle_close(owner, invalid):
    if invalid == "missing":owner.d.manager = None
    elif invalid == "surface":owner.d.manager = NS(create_execution_scope=lambda:Scope())
    else:owner.manager.scope_error = RuntimeError("Synthetic scope unavailable")
    owner.d._apply()
    assert not owner.history and not owner.calls and not owner.d.has_active_background_work()
    owner.d.reject()
    assert owner.finished == [QDialog.Rejected]


@pytest.mark.parametrize("route", ["apply", "history", "close", "preview"])
def test_reading_refusal_precedes_factory_handoff_choices_and_close(owner, route):
    d = owner.d;reader = Reading(d)
    before = len(owner.manager.submissions)
    if route == "apply":d._apply()
    elif route == "history":
        if owner.kind == "batch":d._undo()
        else:d._open_history()
    elif route == "preview":d._start_preview()
    else:d.reject()
    assert not owner.history and not owner.calls and len(owner.manager.submissions) == before
    assert d.isVisible() and not owner.finished
    reader.refuse = False;reader.close();owner.scope.settle(2)
    assert not owner.history and not owner.calls and not owner.finished


def test_explicit_cancel_reaches_original_manager_despite_reading_refusal(owner):
    d = owner.d
    d._apply();attempt = d._active_attempt
    Reading(d)
    QTest.mouseClick(d.cancel_button, Qt.LeftButton)
    assert attempt.stop_requested.is_set() and owner.manager.cancels == [attempt.task.job_id]
    assert d._task is attempt.task and not owner.finished and not owner.background


def test_history_factory_reentry_retains_preparation_without_submitting(owner):
    d = owner.d
    def history(images):
        owner.history.append(tuple(images))
        d._apply()  # Fresh effects during preparation must invalidate the outer request.
        return NS(operation_id="synthetic-history")
    if owner.kind == "batch":d.history_operation_factory = history
    else:d._history_operation_factory = history
    count = len(owner.manager.submissions)
    d._apply()
    assert len(owner.history) == 1 and len(owner.manager.submissions) == count
    assert not owner.calls and d._return_hold is not None
    assert d._return_hold.receipt["history_preparation"].operation_id == "synthetic-history"


def test_history_factory_exception_retains_unknown_preparation_and_allows_idle_close(owner):
    d = owner.d
    partial_preparation = []
    error = RuntimeError("Synthetic exception after History preparation began")
    def history(images):
        owner.history.append(tuple(images))
        partial_preparation.append("original-factory-side-effect")
        raise error
    if owner.kind == "batch":d.history_operation_factory = history
    else:d._history_operation_factory = history
    submitted = len(owner.manager.submissions)
    d._apply()
    held = d._history_preparation_hold
    assert held is not None and held.receipt["history_preparation_error"] is error
    assert held in d._attempts and held.scope.paused and not held.started
    assert partial_preparation == ["original-factory-side-effect"] and not owner.calls
    assert len(owner.manager.submissions) == submitted and not d.has_active_background_work()
    d._apply();d._start_preview()
    assert len(owner.history) == 1 and len(owner.manager.submissions) == submitted
    assert "History factory did not return" in d.summary.text()
    d.reject()
    assert owner.finished == [QDialog.Rejected]


def test_batch_related_checkbox_is_restored_before_settlement(owner):
    if owner.kind != "batch":return
    d = owner.d;item = d.related.topLevelItem(0)
    reader = Reading(d)
    item.setCheckState(0, Qt.Checked)
    assert item.checkState(0) == Qt.Unchecked and d.selected_related_keys() == ()
    reader.refuse = False;reader.close()
    assert item.checkState(0) == Qt.Unchecked
    item.setCheckState(0, Qt.Checked)
    assert d.selected_related_keys() == ("synthetic-related",) and not owner.history


@pytest.mark.parametrize("replacement", ["deleted", "detached"])
def test_batch_related_replacement_with_same_key_refuses_old_item(owner, replacement):
    if owner.kind != "batch":return
    d = owner.d
    original = d.related.topLevelItem(0)
    key = original.data(0, Qt.UserRole)
    def replace():
        with QSignalBlocker(d.related):
            old = d.related.takeTopLevelItem(0)
            new = QTreeWidgetItem([old.text(column) for column in range(d.related.columnCount())])
            new.setData(0, Qt.UserRole, key)
            new.setFlags(new.flags() | Qt.ItemIsUserCheckable)
            new.setCheckState(0, Qt.Unchecked)
            d.related.insertTopLevelItem(0, new)
            if replacement == "deleted":delete(old)
    reader = Reading(d, callback=replace);reader.refuse = False
    original.setCheckState(0, Qt.Checked)
    current = d.related.topLevelItem(0)
    assert current is not original and current.data(0, Qt.UserRole) == key
    assert current.checkState(0) == Qt.Unchecked and not owner.history
    assert "row changed while reading" in d.summary.text()
    if replacement == "deleted":assert not isValid(original)
    else:assert isValid(original) and d.related.indexOfTopLevelItem(original) == -1
