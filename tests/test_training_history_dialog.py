"""Synthetic UI checks for the bounded training review pointer browser."""
from dataclasses import replace
from pathlib import Path
from threading import Event, get_ident
import time

import pytest

from core.background_jobs import BackgroundJobManager
from core.training_run_index import (
    ABSENT_REVISION, TrainingRunIndex, TrainingRunIndexError,
    TrainingRunIndexRecoveryRequired, TrainingRunPage, TrainingRunRecord,
)
from qt_app.training_history_dialog import PAGE_SIZE, TrainingHistoryDialog


def settle(scope, predicate, seconds=5):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        scope.settle(2)
        if predicate():
            return
        time.sleep(.005)
    assert predicate(), "Synthetic training history dialog did not settle"


@pytest.fixture
def jobs():
    value = BackgroundJobManager()
    yield value
    value.shutdown()


def record(tmp_path, number, *, kind="execution", phase="prepared", sequence=None):
    sequence = number if sequence is None else sequence
    return TrainingRunRecord(
        run_id=f"{number:032x}", kind=kind,
        review_path=str(tmp_path / f"review-{number}.json"),
        review_sha256=f"{number:064x}", plan_fingerprint=f"{number + 100:064x}",
        destination=str(tmp_path / f"run-{number}"),
        registry_path=str(tmp_path / "registry.json") if kind == "execution" else "",
        registry_revision=f"{number + 200:064x}" if kind == "execution" else "",
        phase=phase, sequence=sequence,
    )


class Index:
    def __init__(self, records):
        self.records = list(records)
        self.revision = "a" * 64
        self.calls = []
        self.entered, self.release = Event(), Event()
        self.wait = False
        self.page_error = None
        self.forget_error = None
        self.recovery_required = False

    def page(self, *, offset, limit):
        self.calls.append(("page", offset, limit, get_ident()))
        self.entered.set()
        while self.wait and not self.release.is_set():
            time.sleep(.005)
        if self.recovery_required:
            raise TrainingRunIndexRecoveryRequired("Synthetic pending index publication")
        if self.page_error:
            raise self.page_error
        selected = tuple(self.records[offset:offset + limit])
        next_offset = offset + len(selected) if offset + len(selected) < len(self.records) else None
        return TrainingRunPage(selected, len(self.records), offset, next_offset, self.revision)

    def forget(self, run_id, expected_revision):
        self.calls.append(("forget", run_id, expected_revision, get_ident()))
        if self.forget_error:
            raise self.forget_error
        self.records = [item for item in self.records if item.run_id != run_id]
        self.revision = "b" * 64
        return self.revision

    def recover(self):
        self.calls.append(("recover", get_ident()))
        self.recovery_required = False
        self.revision = "c" * 64
        return self.revision


def show(scope, jobs, index):
    value = TrainingHistoryDialog(index, jobs)
    scope.show(value, size=(940, 700))
    settle(scope, lambda: value._task is None)
    return value


def test_constructor_does_no_index_io_and_first_page_is_queued(qt_test_scope, jobs, tmp_path):
    index = Index((record(tmp_path, 2), record(tmp_path, 1)))
    value = TrainingHistoryDialog(index, jobs)
    assert not index.calls and not value.isModal()
    main_thread = get_ident()
    qt_test_scope.show(value, size=(940, 700))
    settle(qt_test_scope, lambda: value._task is None)
    assert index.calls == [("page", 0, PAGE_SIZE, index.calls[0][3])]
    assert index.calls[0][3] != main_thread
    assert value.runs.topLevelItemCount() == 2
    assert value.runs.topLevelItem(0).text(0) == "run-2"
    assert "Saved reviews: 2" in value.page_summary.text()


def test_read_only_history_opens_selection_and_refuses_index_changes(qt_test_scope, jobs, tmp_path):
    row = record(tmp_path, 1)
    index = Index((row,))
    dialog = TrainingHistoryDialog(index, jobs, read_only=True)
    opened, retried = [], []
    dialog.openRunRequested.connect(lambda *args: opened.append(args))
    dialog.retryRetainedRequested.connect(lambda: retried.append(True))
    qt_test_scope.show(dialog, size=(940, 700))
    settle(qt_test_scope, lambda: dialog.runs.topLevelItemCount() == 1)
    dialog.runs.setCurrentItem(dialog.runs.topLevelItem(0))
    dialog.set_retained_index_status("Retained update pending.", retry=True)
    assert dialog.forget_button.isHidden() and dialog.forget_explanation.isHidden()
    assert dialog.retry_retained_button.isHidden()
    dialog._forget_selected()
    dialog._retry_retained()
    dialog.open_button.click()
    assert opened == [(row, index.revision)] and not retried

    index.recovery_required = True
    dialog.refresh_button.click()
    settle(qt_test_scope, lambda: dialog._needs_recovery)
    assert dialog.recover_button.isHidden() and not dialog.open_button.isEnabled()
    assert "owning Training workspace" in dialog.page_summary.text()
    dialog._recover_index()
    assert [call[0] for call in index.calls] == ["page", "page"]
    dialog.close()
    assert not dialog.isVisible()


def test_open_emits_only_selected_pointer_and_snapshot_revision(qt_test_scope, jobs, tmp_path, monkeypatch):
    rows = (record(tmp_path, 3, phase="running"),
            record(tmp_path, 2, kind="readiness", phase="ready"))
    index = Index(rows)
    value = show(qt_test_scope, jobs, index)
    opened = []
    value.openRunRequested.connect(lambda selected, revision: opened.append((selected, revision)))
    with monkeypatch.context() as context:
        context.setattr(Path, "open", lambda *_a, **_k: pytest.fail("history opened a target path"))
        value.runs.setCurrentItem(value.runs.topLevelItem(1))
        value.open_button.click()
    assert opened == [(rows[1], "a" * 64)]
    assert "readiness" in value.detail.text().casefold()


def test_typed_review_labels_annotation_name_and_retry_notice(qt_test_scope, jobs, tmp_path):
    from core.training_run_index import TrainingRunAnnotation
    rows = (replace(record(tmp_path, 4, kind='anima'),
                    annotation=TrainingRunAnnotation(name='Portrait experiment')),
            record(tmp_path, 3, kind='validation'))
    value = show(qt_test_scope, jobs, Index(rows))
    assert value.runs.topLevelItem(0).text(0) == 'Portrait experiment'
    assert value.runs.topLevelItem(0).text(1) == 'Anima run'
    assert value.runs.topLevelItem(1).text(1) == 'Held-out validation'
    value.runs.setCurrentItem(value.runs.topLevelItem(0))
    assert 'Portrait experiment' in value.detail.text()
    retries = []
    value.retryRetainedRequested.connect(lambda: retries.append(True))
    value.set_retained_index_status('Retained review indexing failed.', retry=True)
    assert value.retry_retained_button.isVisible()
    value.retry_retained_button.click()
    assert retries == [True]
    value.set_retained_index_status('', retry=False)
    assert not value.retry_retained_button.isVisible()


def test_empty_history_has_one_guidance_panel_and_failure_is_not_empty(qt_test_scope, jobs):
    index = Index(())
    value = show(qt_test_scope, jobs, index)
    assert value.empty_state.isVisible() and not value.runs.isVisible()
    assert not value.previous_button.isVisible() and not value.next_button.isVisible()
    assert not value.detail.isVisible() and not value.forget_explanation.isVisible()
    assert not value.open_button.isEnabled()
    index.page_error = ValueError("History could not be read")
    value.refresh()
    settle(qt_test_scope, lambda: value._task is None)
    assert not value.empty_state.isVisible()
    assert value.status.text() == "Training History could not be read."
    assert value.page_summary.text() == "Training history unavailable. Choose Refresh to try again."
    assert value.page_error.isVisible() and value.page_error.wordWrap()
    assert value.page_error.text() == "History could not be read"
    index.page_error = None
    value.refresh_button.click()
    settle(qt_test_scope, value.empty_state.isVisible)
    assert not value.page_error.isVisible()


def test_read_only_empty_history_points_to_available_manager_actions(qt_test_scope, jobs):
    from PySide6.QtWidgets import QLabel

    dialog = TrainingHistoryDialog(Index(()), jobs, read_only=True)
    qt_test_scope.show(dialog, size=(940, 700))
    settle(qt_test_scope, dialog.empty_state.isVisible)
    labels = " ".join(label.text() for label in dialog.empty_state.findChildren(QLabel))
    assert "Return to Applications" in labels and "compare samples" in labels
    assert "Dataset" not in labels and not dialog.open_button.isEnabled()


def test_selected_history_action_is_last_and_below_working_set(qt_test_scope, jobs, tmp_path):
    from PySide6.QtCore import QPoint
    from PySide6.QtWidgets import QDialogButtonBox
    value = show(qt_test_scope, jobs, Index((record(tmp_path, 1),)))
    value.runs.setCurrentItem(value.runs.topLevelItem(0))
    qt_test_scope.settle()
    close = value.findChild(QDialogButtonBox).button(QDialogButtonBox.Close)
    pos = lambda button: button.mapTo(value, QPoint(0, 0))
    assert pos(value.open_button).x() > pos(value.forget_button).x() > pos(close).x()
    assert pos(value.open_button).y() > pos(value.runs).y() + value.runs.height()
    assert value.open_button.isEnabled() and value.forget_explanation.isVisible()


def test_shrunk_history_page_explains_how_to_recover(qt_test_scope, jobs):
    value = show(qt_test_scope, jobs, Index(()))
    value._loaded(TrainingRunPage((), 1, 1, None, "a" * 64))
    qt_test_scope.settle()
    assert value.empty_state.isVisible() and not value.runs.isVisible()
    assert "Previous or Refresh" in value.empty_state.text()
    assert value.previous_button.isVisible() and value.previous_button.isEnabled()
    assert "Showing" not in value.page_summary.text()
    assert not value.open_button.isEnabled()


def test_paging_is_newest_first_and_never_requests_over_100(qt_test_scope, jobs, tmp_path):
    rows = tuple(record(tmp_path, number) for number in range(205, 0, -1))
    index = Index(rows)
    value = show(qt_test_scope, jobs, index)
    assert value.runs.topLevelItemCount() == PAGE_SIZE == 100
    value.next_button.click(); settle(qt_test_scope, lambda: value._task is None)
    assert value._offset == 100 and value.runs.topLevelItem(0).text(0) == "run-105"
    value.next_button.click(); settle(qt_test_scope, lambda: value._task is None)
    assert value._offset == 200 and value.runs.topLevelItemCount() == 5
    value.previous_button.click(); settle(qt_test_scope, lambda: value._task is None)
    assert value._offset == 100
    assert all(call[2] <= 100 for call in index.calls if call[0] == "page")


def test_refresh_invalidates_selected_stale_row_until_new_page_arrives(qt_test_scope, jobs, tmp_path):
    index = Index((record(tmp_path, 2), record(tmp_path, 1)))
    value = show(qt_test_scope, jobs, index)
    emitted = []; value.openRunRequested.connect(lambda *args: emitted.append(args))
    value.runs.setCurrentItem(value.runs.topLevelItem(0))
    index.entered.clear(); index.release.clear(); index.wait = True
    value.refresh_button.click(); assert index.entered.wait(2)
    assert value.runs.topLevelItemCount() == 0 and not value.open_button.isEnabled()
    value.open_button.click(); assert not emitted
    index.records = [record(tmp_path, 3)]
    index.release.set(); settle(qt_test_scope, lambda: value._task is None)
    assert value.runs.topLevelItemCount() == 1
    assert value.runs.topLevelItem(0).text(0) == "run-3"


def test_forget_is_stale_guarded_off_thread_and_never_deletes_targets(qt_test_scope, jobs, tmp_path):
    selected = record(tmp_path, 1)
    review = Path(selected.review_path); destination = Path(selected.destination)
    review.write_text("generated review", encoding="utf-8")
    destination.mkdir(); marker = destination / "retained.txt"
    marker.write_text("generated output", encoding="utf-8")
    index = Index((selected,))
    value = show(qt_test_scope, jobs, index)
    main_thread = get_ident()
    value.runs.setCurrentItem(value.runs.topLevelItem(0))
    value.forget_button.click(); settle(qt_test_scope, lambda: value._task is None)
    forget = [call for call in index.calls if call[0] == "forget"]
    assert forget == [("forget", selected.run_id, "a" * 64, forget[0][3])]
    assert forget[0][3] != main_thread
    assert review.read_text(encoding="utf-8") == "generated review"
    assert marker.read_text(encoding="utf-8") == "generated output"
    assert value.runs.topLevelItemCount() == 0
    assert value.empty_state.isVisible()
    assert not value.forget_button.isEnabled()


def test_real_generated_index_pages_and_forgets_through_workers(qt_test_scope, jobs, tmp_path):
    index = TrainingRunIndex(tmp_path / "state/training-runs.json")
    revision = index.register(replace(record(tmp_path, 1), sequence=0), ABSENT_REVISION)
    index.register(replace(record(tmp_path, 2), sequence=0), revision)
    retained = Path(record(tmp_path, 2).destination)
    retained.mkdir(); (retained / "checkpoint.txt").write_text("generated", encoding="utf-8")
    value = show(qt_test_scope, jobs, index)
    assert value.runs.topLevelItem(0).text(0) == "run-2"
    value.runs.setCurrentItem(value.runs.topLevelItem(0))
    value.forget_button.click(); settle(qt_test_scope, lambda: value._task is None)
    assert value.runs.topLevelItemCount() == 1
    assert (retained / "checkpoint.txt").read_text(encoding="utf-8") == "generated"


def test_stale_forget_failure_is_readable_and_requires_refresh(qt_test_scope, jobs, tmp_path):
    index = Index((record(tmp_path, 1),))
    index.forget_error = TrainingRunIndexError("The training run index changed after review. Reload it.")
    value = show(qt_test_scope, jobs, index)
    value.runs.setCurrentItem(value.runs.topLevelItem(0))
    value.forget_button.click(); settle(qt_test_scope, lambda: value._task is None)
    assert "changed after review" in value.status.text().casefold()
    assert value.runs.topLevelItemCount() == 0 and value.refresh_button.isEnabled()


def test_pending_index_offers_only_index_recovery_then_reloads(qt_test_scope, jobs, tmp_path):
    index = Index((record(tmp_path, 1),)); index.recovery_required = True
    value = show(qt_test_scope, jobs, index)
    assert value.recover_button.isVisible() and not value.refresh_button.isEnabled()
    main_thread = get_ident()
    value.recover_button.click(); settle(qt_test_scope, lambda: value._task is None)
    recover = [call for call in index.calls if call[0] == "recover"]
    assert recover and recover[0][1] != main_thread
    assert value.runs.topLevelItemCount() == 1 and not value.recover_button.isVisible()


@pytest.mark.parametrize("malformed", ["oversized", "record", "revision"])
def test_page_error_and_malformed_page_are_held(qt_test_scope, jobs, tmp_path, malformed):
    index = Index(())
    index.page_error = RuntimeError("synthetic saved-list read failure")
    value = show(qt_test_scope, jobs, index)
    assert "synthetic saved-list read failure" in value.page_error.text()
    assert not value.recover_button.isVisible() and value.refresh_button.isEnabled()
    index.page_error = None
    rows = tuple(record(tmp_path, number) for number in range(101, 0, -1))
    if malformed == "oversized":
        page = TrainingRunPage(rows, 101, 0, None, "d" * 64)
    elif malformed == "record":
        page = TrainingRunPage((replace(rows[0], review_sha256="invalid"),), 1, 0, None, "d" * 64)
    else:
        page = TrainingRunPage((rows[0],), 1, 0, None, "z" * 64)
    index.page = lambda **_kwargs: page
    value.refresh_button.click(); settle(qt_test_scope, lambda: value._task is None)
    assert value.runs.topLevelItemCount() == 0
    assert "invalid" in value.status.text().casefold()


def test_close_waits_for_owned_read_and_rejects_late_result(qt_test_scope, jobs, tmp_path):
    index = Index((record(tmp_path, 1),)); index.wait = True
    value = TrainingHistoryDialog(index, jobs)
    qt_test_scope.show(value, size=(940, 700)); assert index.entered.wait(2)
    settle(qt_test_scope, lambda: value._task is not None)
    task = value._task
    value.reject()
    assert value.isVisible() and value._closing
    index.release.set(); settle(qt_test_scope, lambda: value._task is None)
    settle(qt_test_scope, lambda: not value.isVisible())
    assert jobs.get(task.job_id).cancel_requested
    assert value.runs.topLevelItemCount() == 0


def test_cancelled_read_does_not_paint_late_page(qt_test_scope, jobs, tmp_path):
    index = Index((record(tmp_path, 1),)); index.wait = True
    value = TrainingHistoryDialog(index, jobs)
    qt_test_scope.show(value, size=(940, 700)); assert index.entered.wait(2)
    value.cancel_button.click(); index.release.set()
    settle(qt_test_scope, lambda: value._task is None)
    assert value.runs.topLevelItemCount() == 0
    assert "cancel" in value.status.text().casefold()


def test_supported_1080p_empty_loaded_and_recovery_states(qt_test_scope, jobs, tmp_path):
    index = Index((record(tmp_path, 2), record(tmp_path, 1)))
    value = show(qt_test_scope, jobs, index)
    assert value.size().width() <= 1920 and value.size().height() <= 1080
    images = [value.grab()]
    index.recovery_required = True
    value.refresh_button.click(); settle(qt_test_scope, lambda: value._task is None)
    images.append(value.grab())
    for number, image in enumerate(images):
        assert not image.isNull()
        assert image.save(str(tmp_path / f"training-history-{number}.png"))
