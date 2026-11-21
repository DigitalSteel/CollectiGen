"""Synthetic nonmodal experiment browser behavior; no native trainer or user data."""
from __future__ import annotations

from dataclasses import replace
from pathlib import Path
from threading import Event, get_ident
from types import SimpleNamespace
import time

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QMessageBox

from core.background_jobs import BackgroundJobManager
from core.training_run_index import TrainingRunPage, TrainingRunRecord
from qt_app.training_experiments_dialog import TrainingExperimentsDialog


def settle(scope, predicate, seconds=5):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        scope.settle(2)
        if predicate():
            return
        time.sleep(.005)
    assert predicate(), "Experiment dialog did not settle"


@pytest.fixture
def jobs():
    value = BackgroundJobManager()
    yield value
    value.shutdown()


def row(tmp_path, number, *, kind="execution"):
    return TrainingRunRecord(f"{number:032x}", kind,
        str(tmp_path / f"review-{number}.json"), f"{number:064x}",
        f"{number + 20:064x}", str(tmp_path / f"run-{number}"),
        str(tmp_path / "registry.json") if kind == "execution" else "",
        f"{number + 40:064x}" if kind == "execution" else "",
        sequence=number)


class Index:
    def __init__(self, records):
        self.records = tuple(records)
        self.revision = "a" * 64
        self.calls = []
        self.error = None
        self.wait = False
        self.entered = Event()
        self.release = Event()

    def page(self, *, offset, limit):
        self.calls.append((offset, limit, get_ident()))
        self.entered.set()
        while self.wait and not self.release.is_set():
            time.sleep(.005)
        if self.error:
            raise self.error
        chosen = self.records[offset:offset + limit]
        next_offset = offset + len(chosen) if offset + len(chosen) < len(self.records) else None
        return TrainingRunPage(chosen, len(self.records), offset, next_offset, self.revision)

    def snapshot(self):
        return self.records, self.revision

    def update_annotation(self, run_id, annotation, expected_revision):
        assert expected_revision == self.revision
        self.records = tuple(replace(record, annotation=annotation) if record.run_id == run_id
            else record for record in self.records)
        self.revision = "b" * 64
        return self.revision


def show(scope, jobs, index, tmp_path):
    dialog = TrainingExperimentsDialog(index, jobs, tmp_path / "drafts.json")
    scope.show(dialog, size=(1020, 800))
    settle(scope, lambda: dialog._task is None)
    return dialog


def test_first_page_is_background_bounded_and_empty_differs_from_error(qt_test_scope, jobs, tmp_path):
    index = Index(())
    dialog = TrainingExperimentsDialog(index, jobs, tmp_path / "drafts.json")
    assert not index.calls and not dialog.isModal()
    main = get_ident()
    qt_test_scope.show(dialog, size=(1020, 800))
    settle(qt_test_scope, lambda: dialog._task is None)
    assert index.calls == [(0, 100, index.calls[0][2])]
    assert index.calls[0][2] != main
    assert dialog.empty_state.isVisible()
    assert dialog.prepare_button.isVisible()
    assert not dialog.clear_filters_button.isVisible()
    requested = []
    dialog.prepareRequested.connect(lambda: requested.append(True))
    dialog.prepare_button.click()
    assert requested == [True] and not dialog.isVisible()
    index.error = ValueError("synthetic index unavailable")
    # A completed owner stays retired; a fresh entry owns the next index read.
    dialog = TrainingExperimentsDialog(index, jobs, tmp_path / "drafts.json")
    qt_test_scope.show(dialog, size=(1020, 800))
    settle(qt_test_scope, lambda: dialog._task is None)
    assert not dialog.empty_state.isVisible()
    assert "unavailable" in dialog.status.text()


def test_filtered_empty_has_one_clear_recovery_action(qt_test_scope, jobs, tmp_path):
    dialog = show(qt_test_scope, jobs, Index((row(tmp_path, 1),)), tmp_path)
    dialog.search_edit.setText("not-a-run")
    dialog.apply_filter_button.click()
    settle(qt_test_scope, lambda: dialog._task is None)
    assert dialog.empty_state.isVisible()
    assert dialog.clear_filters_button.isVisible()
    assert not dialog.prepare_button.isVisible()
    dialog.clear_filters_button.click()
    settle(qt_test_scope, lambda: dialog._task is None)
    assert not dialog.empty_state.isVisible()
    assert dialog.search_edit.text() == ""


def test_exact_selected_review_and_two_run_compare_dispatch(qt_test_scope, jobs, tmp_path):
    index = Index((row(tmp_path, 3), row(tmp_path, 2), row(tmp_path, 1, kind="readiness")))
    dialog = show(qt_test_scope, jobs, index, tmp_path)
    opened = []
    dialog.openRunRequested.connect(lambda record, revision: opened.append((record.run_id, revision)))
    first, second, readiness = (dialog.runs.topLevelItem(i) for i in range(3))
    first.setSelected(True)
    dialog.open_button.click()
    assert opened == [(index.records[0].run_id, "a" * 64)]
    assert first.text(3) == "SDXL run" and readiness.text(3) == "Readiness check"
    assert dialog.clone_button.isEnabled() is False
    dialog.clone_name.setText("Trial B")
    assert dialog.clone_button.isEnabled()
    second.setSelected(True)
    assert dialog.compare_button.isEnabled() and not dialog.clone_button.isEnabled()
    readiness.setSelected(True)
    assert not dialog.compare_button.isEnabled()
    assert "at most two" in dialog.detail.text()


def test_close_during_background_read_waits_and_suppresses_late_result(qt_test_scope, jobs, tmp_path):
    index = Index((row(tmp_path, 1),))
    index.wait = True
    dialog = TrainingExperimentsDialog(index, jobs, tmp_path / "drafts.json")
    qt_test_scope.show(dialog, size=(1020, 800))
    settle(qt_test_scope, lambda: index.entered.is_set())
    dialog.reject()
    assert dialog._closing and dialog.isVisible()
    index.release.set()
    settle(qt_test_scope, lambda: dialog._task is None)
    assert not dialog.isVisible()


def test_typed_run_labels_remain_openable_but_not_execution_comparable(
        qt_test_scope, jobs, tmp_path):
    index = Index((row(tmp_path, 2, kind="anima"), row(tmp_path, 1, kind="validation")))
    dialog = show(qt_test_scope, jobs, index, tmp_path)
    first, second = (dialog.runs.topLevelItem(i) for i in range(2))
    assert first.text(3) == "Anima run" and second.text(3) == "Held-out validation"
    first.setSelected(True)
    assert dialog.open_button.isEnabled() and not dialog.clone_button.isEnabled()
    second.setSelected(True)
    assert not dialog.compare_button.isEnabled()


def test_annotation_and_clone_actions_keep_exact_selection(qt_test_scope, jobs, tmp_path):
    index = Index((row(tmp_path, 1),))
    dialog = show(qt_test_scope, jobs, index, tmp_path)
    selected = dialog.runs.topLevelItem(0)
    selected.setSelected(True)
    calls = []
    dialog.service.annotate = lambda *args, **kwargs: calls.append(("annotate", args, kwargs)) or "b" * 64
    dialog.name_edit.setText("Experiment A")
    dialog.notes_edit.setPlainText("Small controlled trial")
    dialog.favorite.setChecked(True)
    dialog.save_button.click()
    settle(qt_test_scope, lambda: any(call[0] == "annotate" for call in calls) and dialog._task is None)
    assert calls[0][1] == (index.records[0].run_id, "a" * 64)
    assert calls[0][2] == {"name": "Experiment A", "notes": "Small controlled trial", "favorite": True}
    selected = dialog.runs.topLevelItem(0)
    selected.setSelected(True)
    dialog.clone_name.setText("New exact draft")
    draft = object()
    dialog.service.clone = lambda *args, **kwargs: calls.append(("clone", args, kwargs)) or draft
    delivered = []
    dialog.draftCreated.connect(delivered.append)
    dialog.clone_button.click()
    settle(qt_test_scope, lambda: bool(delivered))
    assert delivered == [draft]
    assert calls[-1][1][:3] == (index.records[0].run_id, "a" * 64, "New exact draft")


def test_comparison_shows_exact_selected_settings_without_machine_paths(qt_test_scope, jobs, tmp_path):
    index = Index((row(tmp_path, 2), row(tmp_path, 1)))
    dialog = show(qt_test_scope, jobs, index, tmp_path)
    first, second = (dialog.runs.topLevelItem(i) for i in range(2))
    first.setSelected(True); second.setSelected(True)
    def reviewed(record, seed):
        return SimpleNamespace(record=record, package_fingerprint=f"{seed:064x}",
            candidate_manifest={"goal": {"text": "synthetic goal", "kind": "concept"},
                "selection_scope": {"source_label": "Selected images",
                    "frozen_selection": [f"synthetic-{seed}"]},
                "profile": {"name": "Reviewed caption profile"}},
            configuration={"target": {"model_family": "SDXL", "model_version": "1.0",
                    "base_model_id": "sha256:" + "a" * 64},
                "weighting": {"epochs": 2, "repeats": 1},
                "optimization_request": {"seed": seed, "learning_rate": .0001,
                    "batch_size": 1, "precision": "bf16"}})
    comparison = SimpleNamespace(first=reviewed(index.records[0], 42),
        second=reviewed(index.records[1], 43), differences=("Seed", "Recorded outcome"),
        first_outcome=SimpleNamespace(indexed_phase='completed', process_state='exited_unverified',
            exit_code=0, observed_step=12, observed_loss=0.2, observed_gaps=False,
            trial_status='none', evidence='Exact synthetic process receipt; image quality unmeasured.'),
        second_outcome=SimpleNamespace(indexed_phase='failed', process_state='failed',
            exit_code=1, observed_step=8, observed_loss=0.4, observed_gaps=True,
            trial_status='none', evidence='Exact synthetic process receipt; image quality unmeasured.'))
    dialog.service.compare = lambda *_a, **_k: comparison
    dialog.compare_button.click()
    settle(qt_test_scope, lambda: dialog._task is None)
    text = dialog.comparison.toPlainText()
    assert '"seed": 42' in text and '"seed": 43' in text
    assert '"indexed_phase": "completed"' in text and '"indexed_phase": "failed"' in text
    assert '"observed_training_loss": 0.2' in text
    assert 'Recorded outcome' in dialog.detail.text()
    assert 'FIRST: indexed completed' in dialog.outcome_summary.text()
    assert 'SECOND: indexed failed' in dialog.outcome_summary.text()
    assert 'last observed training loss 0.2' in dialog.outcome_summary.text()
    assert 'quality are not reverified' in dialog.detail.text()
    assert "Seed" in dialog.detail.text()
    assert str(tmp_path) not in text
    assert dialog.comparison_table.isVisible()
    assert not dialog.notes_edit.isVisible()
    labels = [dialog.comparison_table.item(i, 0).text()
        for i in range(dialog.comparison_table.rowCount())]
    assert any(label.startswith("Goal") for label in labels)
    assert "Model family" in labels and "Learning rate" in labels
    seed_row = next(i for i, label in enumerate(labels) if label.startswith("Seed"))
    assert "changed" in labels[seed_row]
    assert dialog.comparison_table.item(seed_row, 1).background().style() != Qt.NoBrush
    assert dialog.comparison_table.item(seed_row, 1).text() == "42"
    assert not any("{" in dialog.comparison_table.item(i, 1).text() for i in range(len(labels)))
    assert dialog.advanced_button.isVisible() and not dialog.comparison.isVisible()
    dialog.advanced_button.click()
    assert dialog.comparison.isVisible()


def test_unsaved_selection_refresh_and_close_require_explicit_choice(
        qt_test_scope, jobs, tmp_path, monkeypatch):
    index = Index((row(tmp_path, 2), row(tmp_path, 1)))
    dialog = show(qt_test_scope, jobs, index, tmp_path)
    first, second = (dialog.runs.topLevelItem(i) for i in range(2))
    first.setSelected(True)
    dialog.name_edit.setText("Pending experiment")
    assert dialog.has_unsaved_changes()
    answers = iter((QMessageBox.Cancel, QMessageBox.Discard, QMessageBox.Save,
        QMessageBox.Cancel, QMessageBox.Discard))
    monkeypatch.setattr(QMessageBox, "question", lambda *_args: next(answers))
    monkeypatch.setattr("qt_app.training_experiments_dialog.question_with_learning", lambda *_args: next(answers))
    second.setSelected(True)
    assert dialog.name_edit.text() == "Pending experiment"
    assert [item.data(0, Qt.UserRole)[0] for item in dialog.runs.selectedItems()] == [index.records[0].run_id]
    second.setSelected(True)
    assert len(dialog.runs.selectedItems()) == 2
    assert not dialog.has_unsaved_changes()
    dialog._select_identities(((index.records[0].run_id, index.records[0].sequence),))
    dialog.notes_edit.setPlainText("Saved after refresh")
    dialog.refresh()
    settle(qt_test_scope, lambda: dialog._task is None and len(index.calls) >= 3)
    assert index.records[0].annotation.notes == "Saved after refresh"
    first = dialog.runs.topLevelItem(0)
    first.setSelected(True)
    dialog.favorite.setChecked(True)
    assert dialog.has_unsaved_changes()
    dialog.reject()
    assert dialog.isVisible() and dialog.favorite.isChecked()
    dialog.reject()
    assert not dialog.isVisible()


def test_failed_annotation_save_keeps_edits_and_filter_search_crosses_page(
        qt_test_scope, jobs, tmp_path, monkeypatch):
    index = Index(tuple(row(tmp_path, number) for number in range(205, 0, -1)))
    dialog = show(qt_test_scope, jobs, index, tmp_path)
    try:
        first = dialog.runs.topLevelItem(0)
        first.setSelected(True)
        dialog.name_edit.setText("Unsaved name")
        def fail(*_args, **_kwargs):
            raise ValueError("synthetic save failure")
        dialog.service.annotate = fail
        answers = iter((QMessageBox.Save,))
        monkeypatch.setattr(QMessageBox, "question",
            lambda *_args: next(answers, QMessageBox.Discard))
        monkeypatch.setattr("qt_app.training_experiments_dialog.question_with_learning",
            lambda *_args: next(answers, QMessageBox.Discard))
        dialog.next_button.click()
        settle(qt_test_scope, lambda: dialog._task is None)
        assert "synthetic save failure" in dialog.status.text(), dialog.status.text()
        assert dialog._offset == 0 and dialog.name_edit.text() == "Unsaved name"
        assert dialog.name_edit.isVisible()
        assert dialog.runs.selectedItems() == [first]
        dialog.search_edit.setText(index.records[150].run_id)
        dialog.apply_filter_button.click()
        settle(qt_test_scope, lambda: dialog._task is None and dialog.summary.text().startswith("Matching"))
        assert dialog.runs.topLevelItemCount() == 1
        assert dialog.runs.topLevelItem(0).data(0, Qt.UserRole)[0] == index.records[150].run_id
    finally:
        dialog._allow_close = True
        dialog.reject()


def test_close_during_failed_save_remains_open_with_annotation(
        qt_test_scope, jobs, tmp_path):
    index = Index((row(tmp_path, 1),))
    dialog = show(qt_test_scope, jobs, index, tmp_path)
    entered, release = Event(), Event()
    try:
        dialog.runs.topLevelItem(0).setSelected(True)
        dialog.notes_edit.setPlainText("Keep this unsaved note")
        def fail_later(*_args, **_kwargs):
            entered.set()
            release.wait(5)
            raise ValueError("synthetic delayed save failure")
        dialog.service.annotate = fail_later
        dialog.save_button.click()
        settle(qt_test_scope, entered.is_set)
        dialog.reject()
        assert dialog._closing and dialog.isVisible()
        release.set()
        settle(qt_test_scope, lambda: dialog._task is None)
        assert dialog.isVisible() and dialog.has_unsaved_changes()
        assert dialog.notes_edit.toPlainText() == "Keep this unsaved note"
    finally:
        release.set()
        dialog._allow_close = True
        dialog.reject()


def test_close_ready_signal_only_after_guarded_successful_save(
        qt_test_scope, jobs, tmp_path, monkeypatch):
    index = Index((row(tmp_path, 1),))
    dialog = show(qt_test_scope, jobs, index, tmp_path)
    delivered = []
    dialog.editorCloseReady.connect(lambda: delivered.append("ready"))
    dialog.runs.topLevelItem(0).setSelected(True)
    dialog.notes_edit.setPlainText("Persist before exit")
    monkeypatch.setattr(QMessageBox, "question", lambda *_args: QMessageBox.Save)
    monkeypatch.setattr("qt_app.training_experiments_dialog.question_with_learning", lambda *_args: QMessageBox.Save)
    dialog.request_shell_close()
    assert dialog.isVisible() and not delivered
    settle(qt_test_scope, lambda: not dialog.isVisible())
    assert index.records[0].annotation.notes == "Persist before exit"
    assert delivered == ["ready"]

    other = show(qt_test_scope, jobs, Index((row(tmp_path, 2),)), tmp_path)
    unrelated = []
    other.editorCloseReady.connect(lambda: unrelated.append("ready"))
    other.runs.topLevelItem(0).setSelected(True)
    other.notes_edit.setPlainText("Ordinary save")
    other.save_button.click()
    settle(qt_test_scope, lambda: other._task is None)
    assert not unrelated and other.isVisible()
    other.notes_edit.setPlainText("Manual close after another edit")
    other.reject()
    settle(qt_test_scope, lambda: not other.isVisible())
    assert not unrelated
