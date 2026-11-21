"""Synthetic Training navigation and Dataset handoff; no saved user work."""

from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from qt_app import training_workspace


class _Status:
    def __init__(self):
        self.value = ""

    def setText(self, value):
        self.value = value


class _Signal:
    def __init__(self):
        self.callbacks = []

    def connect(self, callback):
        self.callbacks.append(callback)

    def emit(self, *args):
        for callback in self.callbacks:
            callback(*args)


class _Catalog:
    def __init__(self):
        self.groups = {}
        self.drafts = {}

    def resolve_collection(self, key, fingerprint):
        value = self.groups.get(key)
        if value is None or training_workspace.group_fingerprint(value) != fingerprint:
            raise ValueError("Collection changed or disappeared. Reload the list.")
        return value

    def resolve_draft(self, key, fingerprint):
        value = self.drafts.get(key)
        if value is None or value.fingerprint != fingerprint:
            raise ValueError("Draft changed or disappeared. Reload the list.")
        return value


class _Page:
    def __init__(self):
        self._review = None
        self._planning = False
        self._shutdown = False
        self._task = None
        self._cancelled = False
        self._training_recheck_task = None
        self._package_retry_intent = None
        self.status = _Status()
        self.catalog = _Catalog()
        self.show_review = Mock()
        self.show_overview = Mock()
        self.clear_package_retry = Mock()
        self.refresh_collections_on_return = Mock()
        self.planning_updates = []
        self.pending_recheck = None

    def set_planning(self, busy, message=""):
        self._planning = bool(busy)
        self.planning_updates.append((busy, message))
        if message:
            self.status.setText(message)

    def _start(
        self, _label, operation, complete, *,
        cancel_message="Training list check cancelled. Choose Refresh to try again.",
    ):
        self._cancelled = False
        task = SimpleNamespace(signals=SimpleNamespace(complete=_Signal(), failed=_Signal(), cancelled=_Signal()))
        self._task = task
        self.pending_recheck = (task, operation, complete, cancel_message)

    def cancel_check(self):
        self._cancelled = True
        self.status.setText("Cancelling the saved-work check…")

    def deliver_recheck(self, *, cancelled=False):
        task, operation, complete, cancel_message = self.pending_recheck
        self.pending_recheck = None
        self._task = None
        if cancelled:
            self.status.setText(cancel_message)
            task.signals.cancelled.emit()
            return
        try:
            result = operation()
        except Exception as exc:
            self.status.setText(str(exc))
            task.signals.failed.emit(str(exc))
            return
        if self._cancelled:
            self.status.setText(cancel_message)
        else:
            complete(result)
        task.signals.complete.emit(result)


class _Dataset:
    def __init__(self, *, starts=True):
        self.starts = starts
        self._training_candidate_task = None
        self._training_package_task = None
        self.calls = []
        self.cancel_projection = Mock()
        self.cancel_data_task = Mock()
        self.open_concept_groups = Mock()

    def plan_concept_training(self, group):
        self.calls.append(("collection", group))
        if self.starts:
            self._training_candidate_task = object()

    def resume_training_dataset_draft(self, *, draft):
        self.calls.append(("draft", draft))
        if self.starts:
            self._training_candidate_task = object()


class _Shell:
    def __init__(self, dataset=None):
        self.index = 0
        self.ensure_calls = []
        self.pending = []
        self.navigation = SimpleNamespace(setCurrentRow=self._navigate)
        self.stack = SimpleNamespace(currentIndex=lambda: self.index)
        self.training_page = _Page()
        if dataset is not None:
            self.dataset_page = dataset

    def _navigate(self, index):
        self.index = index

    def _ensure_page(self, index):
        self.ensure_calls.append(index)

    def _queue_dataset_page_action(self, action):
        if not hasattr(self, "dataset_page"):
            self.pending.append(action)
            self._ensure_page(2)
            return True
        return action()

    def deliver_dataset(self, dataset):
        self.dataset_page = dataset
        results = [action() for action in self.pending]
        self.pending.clear()
        return results


def test_saved_collection_waits_for_dataset_and_dispatches_exact_selection():
    shell = _Shell()
    group = {"id": "collection-1", "name": "Synthetic collection"}
    shell.training_page.catalog.groups[group["id"]] = group
    assert training_workspace.open_training_workspace(shell, group=group)
    assert shell.index == 8 and shell.ensure_calls == [8, 2]
    assert len(shell.pending) == 1

    dataset = _Dataset()
    assert shell.deliver_dataset(dataset) == [True]
    assert not dataset.calls
    shell.training_page.deliver_recheck()
    assert dataset.calls == [("collection", group)]
    assert shell.training_page._planning


def test_draft_dispatches_exact_saved_context_and_cancelled_goal_starts_nothing():
    draft = SimpleNamespace(draft_id="draft-1", fingerprint="revision-1", goal="Synthetic style")
    dataset = _Dataset(starts=False)
    shell = _Shell(dataset)
    shell.training_page.catalog.drafts[draft.draft_id] = draft
    assert training_workspace.open_training_workspace(shell, draft=draft)
    assert not dataset.calls
    shell.training_page.deliver_recheck()
    assert dataset.calls == [("draft", draft)]
    assert not shell.training_page._planning
    assert "not started" in shell.training_page.status.value
    assert draft.goal == "Synthetic style"


@pytest.mark.parametrize("kind,change", (("collection", "changed"), ("collection", "deleted"),
                                         ("draft", "changed"), ("draft", "deleted")))
def test_deferred_saved_identity_change_stops_before_dataset_planning(kind, change):
    shell = _Shell()
    group = {"id": "saved-group", "name": "Original"}
    draft = SimpleNamespace(draft_id="saved-draft", fingerprint="revision-1")
    shell.training_page.catalog.groups[group["id"]] = group
    shell.training_page.catalog.drafts[draft.draft_id] = draft
    selected = {"group": group} if kind == "collection" else {"draft": draft}
    assert training_workspace.open_training_workspace(shell, **selected)
    if kind == "collection":
        if change == "changed":
            shell.training_page.catalog.groups[group["id"]] = {**group, "name": "Newer"}
        else:
            del shell.training_page.catalog.groups[group["id"]]
    elif change == "changed":
        shell.training_page.catalog.drafts[draft.draft_id] = SimpleNamespace(
            draft_id=draft.draft_id, fingerprint="revision-2",
        )
    else:
        del shell.training_page.catalog.drafts[draft.draft_id]
    dataset = _Dataset()
    assert shell.deliver_dataset(dataset) == [True]
    shell.training_page.deliver_recheck()
    assert not dataset.calls and not shell.training_page._planning
    assert "Reload the list" in shell.training_page.status.value


def test_cancel_pending_dataset_start_prevents_later_plan():
    shell = _Shell()
    group = {"id": "pending", "name": "Synthetic"}
    shell.training_page.catalog.groups[group["id"]] = group
    assert training_workspace.open_training_workspace(shell, group=group)
    assert shell.training_page._planning and len(shell.pending) == 1
    training_workspace._cancel_training(shell)
    assert not shell.training_page._planning
    dataset = _Dataset()
    assert shell.deliver_dataset(dataset) == [False]
    assert not dataset.calls and shell.training_page.pending_recheck is None


def test_unrelated_saved_work_check_cannot_be_mistaken_for_recheck():
    shell = _Shell()
    group = {"id": "pending", "name": "Synthetic"}
    shell.training_page.catalog.groups[group["id"]] = group
    assert training_workspace.open_training_workspace(shell, group=group)
    shell.training_page._task = object()
    dataset = _Dataset()
    assert shell.deliver_dataset(dataset) == [False]
    assert not shell.training_page._planning and not dataset.calls
    assert shell.training_page.pending_recheck is None
    assert "current saved-work check" in shell.training_page.status.value


def test_cancel_saved_identity_recheck_clears_planning_without_dataset_cancel():
    dataset = _Dataset()
    shell = _Shell(dataset)
    group = {"id": "pending", "name": "Synthetic"}
    shell.training_page.catalog.groups[group["id"]] = group
    assert training_workspace.open_training_workspace(shell, group=group)
    training_workspace._cancel_training(shell)
    shell.training_page.deliver_recheck(cancelled=True)
    assert not shell.training_page._planning and not dataset.calls
    assert "Prepare Training again" in shell.training_page.status.value
    assert "Refresh" not in shell.training_page.status.value
    dataset.cancel_data_task.assert_not_called()


def test_cancelled_recheck_late_success_cannot_launch_plan():
    dataset = _Dataset()
    shell = _Shell(dataset)
    group = {"id": "late", "name": "Synthetic"}
    shell.training_page.catalog.groups[group["id"]] = group
    assert training_workspace.open_training_workspace(shell, group=group)
    training_workspace._cancel_training(shell)
    shell.training_page.deliver_recheck()
    assert not shell.training_page._planning and not dataset.calls
    assert "cancelled" in shell.training_page.status.value


def test_cancel_training_never_cancels_unrelated_dataset_work():
    dataset = _Dataset()
    shell = _Shell(dataset)
    training_workspace._cancel_training(shell)
    dataset.cancel_data_task.assert_not_called()
    dataset._training_package_task = SimpleNamespace(cancel=Mock())
    training_workspace._cancel_training(shell)
    dataset.cancel_data_task.assert_called_once_with()
    assert shell.training_page._planning


def test_noninterruptible_recovery_does_not_pretend_to_cancel():
    dataset = _Dataset()
    shell = _Shell(dataset)
    dataset._training_package_task = object()
    training_workspace._cancel_training(shell)
    dataset.cancel_data_task.assert_not_called()
    assert shell.training_page._planning
    assert "must finish safely" in shell.training_page.status.value


def test_rule_collection_routes_to_dataset_and_reviewed_handoff_uses_dataset_checks():
    dataset = _Dataset()
    shell = _Shell(dataset)
    group = {"id": "dynamic-1", "rules": {"minimum": 2}}
    assert not training_workspace.open_training_workspace(shell, group=group)
    dataset.open_concept_groups.assert_called_once_with(selected_group_id="dynamic-1")
    shell.training_page.refresh_collections_on_return.assert_called_once_with()
    assert not dataset.calls and shell.index == 2

    dataset.open_concept_groups.reset_mock()
    assert training_workspace.open_training_workspace(shell, group=group, collection_reviewed=True)
    assert dataset.calls == [("collection", group)]
    dataset.open_concept_groups.assert_not_called()
    assert shell.index == 8


def test_active_review_blocks_another_plan_without_changing_dataset():
    dataset = _Dataset()
    shell = _Shell(dataset)
    shell.training_page._review = object()
    assert not training_workspace.open_training_workspace(shell, group={"id": "later"})
    assert not dataset.calls
    shell.training_page.show_review.assert_called_once_with()
    assert "current training review" in shell.training_page.status.value


def test_collection_goal_cancel_preserves_collection_review():
    from qt_app.dataset_page import DatasetPage

    collection_dialog = SimpleNamespace(complete_training_handoff=Mock())
    shell = SimpleNamespace(open_training_workspace=Mock(return_value=False))
    dataset = SimpleNamespace(_shutdown_requested=False, window=lambda: shell)
    group = {"id": "kept", "rules": {"minimum": 2}}
    DatasetPage._complete_concept_training_handoff(dataset, collection_dialog, group)
    shell.open_training_workspace.assert_called_once_with(group=group, collection_reviewed=True)
    collection_dialog.complete_training_handoff.assert_not_called()


def test_models_and_trainer_setup_use_existing_owners_without_touching_draft():
    shell = _Shell()
    shell.state = object()
    shell.setup_page = SimpleNamespace(open_models_workspace=Mock(), open_training_setup=Mock())
    draft = {"id": "saved-draft"}
    shell.training_page.draft = draft

    training_workspace._setup(shell)
    training_workspace._models(shell)
    shell.setup_page.open_training_setup.assert_called_once_with()
    shell.setup_page.open_models_workspace.assert_called_once_with()
    assert 6 in shell.ensure_calls and shell.training_page.draft is draft


@pytest.mark.parametrize("action,expected_package_calls", [("close", 0), ("package", 1)])
@pytest.mark.parametrize("retained", [True,False])
def test_dataset_retains_candidate_review_and_runs_existing_finish_action(
    monkeypatch, action, expected_package_calls, retained,
):
    from qt_app import dataset_page as module

    plan = SimpleNamespace(cancelled=False, count=lambda kind: 1 if kind == "include" else 0)
    dialog = SimpleNamespace(plan=plan, action="close", _refresh_required=False,
                             exec=Mock(), accept=Mock(), package_requested=Mock())
    def request():
        dialog.package_requested.connect.call_args.args[0]()
    def modal():
        if action=="package":request()
    dialog.exec.side_effect=modal
    monkeypatch.setattr(module, "TrainingCandidatePlanDialog", lambda *_args, **_kwargs: dialog)
    monkeypatch.setattr(module, "TrainingCandidateReviewSession", lambda *_args: object())
    monkeypatch.setattr(module, "ModelResourceRegistry", lambda _path: object())
    callbacks = []
    shell = SimpleNamespace(retain_training_review=lambda review, finished:
                            (callbacks.append((review, finished)) or True) if retained else False)
    dataset = SimpleNamespace(
        _training_candidate_scope=(), _training_candidate_scope_context=None,
        _training_candidate_guard_selection=False, _training_candidate_dataset_context=None,
        _training_candidate_plan=None, _training_candidate_draft=object(),
        _shutdown_requested=False, _finish_training_candidate_task=Mock(),
        selected_paths=lambda: (), header=SimpleNamespace(set_status=Mock()),
        training_plan_drafts=object(), pool=object(), state=SimpleNamespace(jobs=object()),
        window=lambda: shell, _choose_training_package_destination=Mock(),
        _notify_background_work_finished=Mock(),
    )

    module.DatasetPage._training_candidate_complete(dataset, plan)
    if retained:
        assert callbacks and callbacks[0][0] is dialog
        dialog.exec.assert_not_called()
        assert dataset._choose_training_package_destination.call_count==0
        if action=="package":request()
        callbacks[0][1](0)
    else:
        assert not callbacks
        dialog.exec.assert_called_once_with()
    assert dataset._training_candidate_plan is plan
    assert dataset._training_candidate_draft is None
    assert dataset._training_candidate_plan is plan
    assert dataset._choose_training_package_destination.call_count == expected_package_calls
    if expected_package_calls:
        dataset._choose_training_package_destination.assert_called_once_with(plan,review=dialog)
        dialog.accept.assert_called_once_with()
        dataset._notify_background_work_finished.assert_not_called()
    else:
        dialog.accept.assert_not_called()
        dataset._notify_background_work_finished.assert_called_once_with()


def test_hidden_retained_review_keeps_exact_refresh_owner(qt_test_scope):
    from PySide6.QtCore import Signal
    from PySide6.QtWidgets import QDialog
    from qt_app.training_candidate_review import TrainingCandidateReviewSession

    class Review(QDialog):
        fix_requested = Signal(object)
        cancel_review_requested = Signal()
        duplicate_review_requested = Signal(object)

    plan = object()
    dialog = Review()
    dialog.plan = plan
    qt_test_scope.show(dialog)
    dataset = object()
    page = SimpleNamespace(dataset=dataset, _dataset_scope_generation=2, _shutdown_requested=False)
    session = TrainingCandidateReviewSession(page, dialog)
    owner = SimpleNamespace(_review=dialog)
    dialog._training_workspace_owner = owner
    dialog.hide()
    assert not dialog.isVisible()
    assert session._current(plan)

    owner._review = None
    assert not session._current(plan)
    owner._review = Review()
    assert not session._current(plan)
    owner._review = dialog
    page.dataset = object()
    assert not session._current(plan)
    page.dataset = dataset
    page._dataset_scope_generation += 1
    assert not session._current(plan)
    page._dataset_scope_generation -= 1
    page._shutdown_requested = True
    assert not session._current(plan)
    page._shutdown_requested = False
    assert not session._current(object())
