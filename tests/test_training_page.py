"""Synthetic Training navigation, stale delivery and retained review checks."""
from threading import Event, get_ident
from types import SimpleNamespace
import time

import pytest
from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog, QGroupBox, QLabel, QLineEdit, QStackedWidget, QVBoxLayout, QWidget

from core.background_jobs import BackgroundJobManager
from core.training_run_index import TrainingRunPage
from qt_app.training_page import TrainingPage
from qt_app.training_workflow_controller import TrainingWorkflowController
from qt_app.training_workspace import retry_training_package, sync_training_progress


class Controller(QObject):
    workspaceChanged = Signal()

    def __init__(self):
        super().__init__()
        self.reviews = ()
        self.opened = None
        self.history_calls = 0

    def open_reviews(self): return self.reviews
    def show_review(self, dialog): self.opened = dialog
    def history(self): self.history_calls += 1


class Catalog:
    def __init__(self):
        self.calls = []
        self.resolved = []
        self.value = object()
        self.failure = ""
        self.rows = (SimpleNamespace(key="one", name="Character study", detail="12 images", fingerprint="exact", member_count=12),)

    def page(self, **kwargs):
        self.calls.append((get_ident(), kwargs))
        if self.failure: raise ValueError(self.failure)
        return SimpleNamespace(rows=self.rows, total=len(self.rows), offset=kwargs["offset"], next_offset=None, issues=())

    def resolve_collection(self, key, fingerprint):
        self.resolved.append((key, fingerprint, get_ident()))
        if self.failure: raise ValueError(self.failure)
        return self.value

    resolve_draft = resolve_collection


@pytest.fixture
def jobs():
    manager = BackgroundJobManager()
    yield manager
    manager.shutdown()


def settle(scope, predicate):
    deadline = time.monotonic() + 8
    while time.monotonic() < deadline:
        scope.settle(2)
        if predicate(): return
        time.sleep(.005)
    assert predicate()


def show(scope, jobs, catalog=None):
    catalog = catalog or Catalog()
    page = TrainingPage(jobs, catalog, Controller())
    scope.show(page, size=(1500, 940))
    settle(scope, lambda: page._task is None and page._loaded)
    return page, catalog


def test_catalog_is_lazy_off_thread_and_selection_rechecked(qt_test_scope, jobs):
    catalog = Catalog()
    page = TrainingPage(jobs, catalog, Controller())
    assert not catalog.calls
    qt_test_scope.show(page, size=(1500, 940))
    settle(qt_test_scope, lambda: page._loaded)
    assert catalog.calls[0][0] != get_ident()
    assert catalog.calls[0][1]["limit"] == 100
    assert not page.pagination.isVisible()
    assert page.scope.isVisible()
    assert page.open_button.isVisible()
    received = []
    page.collection_requested.connect(received.append)
    page.items.setCurrentItem(page.items.topLevelItem(0))
    page.open_selected()
    settle(qt_test_scope, lambda: page._task is None)
    assert received == [catalog.value]
    assert catalog.resolved[0][:2] == ("one", "exact")
    assert catalog.resolved[0][2] != get_ident()


def test_package_recovery_without_related_draft_keeps_browse_all(qt_test_scope,jobs):
    page,catalog=show(qt_test_scope,jobs)
    catalog.rows=()
    page.show_package_recovery_drafts({"kind":"collectigen_training_candidate_plan"})
    settle(qt_test_scope,lambda:page._task is None and page.kind.currentData()=="drafts")
    assert page.all_drafts_button.isVisible()
    assert page.empty.isVisible()
    assert page.empty.title_label.text()=="No related saved draft found"
    assert "held" in page.empty.text().casefold()
    page.all_drafts_button.click()
    settle(qt_test_scope,lambda:page._task is None)
    assert not page.all_drafts_button.isVisible()
    assert page._package_recovery_manifest is None


@pytest.mark.parametrize("close_during_search",[False,True])
def test_package_finder_search_failure_or_close_keeps_recovery_safe(
    qt_test_scope,jobs,monkeypatch,tmp_path,close_during_search,
):
    from PySide6.QtWidgets import QFileDialog
    from core.training_package import TrainingPackageService
    page,_catalog=show(qt_test_scope,jobs)
    entered=Event();release=Event();attempts=[]
    def search(_folder,**_kwargs):
        attempts.append(True)
        if len(attempts)==1:
            entered.set()
            assert release.wait(5)
            raise OSError("Synthetic unavailable package location")
        return ()
    monkeypatch.setattr(TrainingPackageService,"recovery_choices",staticmethod(search))
    monkeypatch.setattr(QFileDialog,"getExistingDirectory",lambda *_a:str(tmp_path))
    QTest.mouseClick(page.package_recovery_button,Qt.LeftButton)
    finder=page._recovery_finder
    QTest.mouseClick(finder.folder_button,Qt.LeftButton)
    try:
        settle(qt_test_scope,entered.is_set)
        assert not finder.folder_button.isEnabled()
        if close_during_search:
            QTest.mouseClick(finder.close_button,Qt.LeftButton)
            assert page._recovery_finder is None
        release.set()
        settle(qt_test_scope,lambda:page._task is None)
        if close_during_search:
            assert page._recovery_finder is None and not finder.isVisible()
        else:
            assert "unavailable package location" in finder.status.text()
            assert finder.folder_button.isEnabled() and finder.browse_receipt_button.isEnabled()
            QTest.mouseClick(finder.folder_button,Qt.LeftButton)
            settle(qt_test_scope,lambda:page._task is None and "No interrupted packages" in finder.status.text())
            QTest.mouseClick(finder.close_button,Qt.LeftButton)
        assert len(attempts)==(1 if close_during_search else 2)
    finally:
        release.set()


def test_saved_draft_is_exact_and_stale_item_does_not_dispatch(qt_test_scope, jobs):
    page, catalog = show(qt_test_scope, jobs)
    page.kind.setCurrentIndex(1)
    settle(qt_test_scope, lambda: page._task is None)
    received = []
    page.draft_requested.connect(received.append)
    page.items.setCurrentItem(page.items.topLevelItem(0))
    catalog.failure = "Saved draft changed. Refresh and review it again."
    page.open_selected()
    settle(qt_test_scope, lambda: page._task is None)
    assert not received
    assert "changed" in page.status.text()
    catalog.failure = ""
    page.open_selected()
    settle(qt_test_scope, lambda: page._task is None)
    assert received == [catalog.value]


def test_package_preview_retry_rechecks_draft_and_clears_on_changed_selection(qt_test_scope, jobs):
    page, catalog = show(qt_test_scope, jobs)
    page.kind.setCurrentIndex(1)
    settle(qt_test_scope, lambda: page._task is None)
    page.items.setCurrentItem(page.items.topLevelItem(0))
    plan = object()
    destination = "synthetic-package"
    previews = []
    def start_preview(candidate, path):
        previews.append((candidate, path))
        dataset._training_package_task = object()
    dataset = SimpleNamespace(
        _training_candidate_plan=plan, _training_package_task=None,
        _start_training_package_preview=start_preview,
    )
    shell = SimpleNamespace(training_page=page, dataset_page=dataset)
    page.remember_package_preview(plan, destination)
    assert page.retry_package_button.isVisible()
    retry_training_package(shell)
    settle(qt_test_scope, lambda: page._task is None)
    assert catalog.resolved[-1][:2] == ("one", "exact")
    assert previews == [(plan, destination)]

    dataset._training_package_task = None
    page.remember_package_preview(plan, destination)
    catalog.failure = "This draft changed or disappeared. Reload the list."
    retry_training_package(shell)
    settle(qt_test_scope, lambda: page._task is None)
    assert previews == [(plan, destination)]
    assert not page.retry_package_button.isVisible()
    assert "Refresh" in page.status.text()

    catalog.failure = ""
    page.remember_package_preview(plan, destination)
    dataset._training_candidate_plan = object()
    retry_training_package(shell)
    assert not page.retry_package_button.isVisible()
    assert previews == [(plan, destination)]

    dataset._training_candidate_plan = plan
    page.remember_package_preview(plan, destination)
    page.kind.setCurrentIndex(0)
    settle(qt_test_scope, lambda: page._task is None)
    assert page._package_retry_intent is None


def test_failed_package_preview_shows_contextual_retry_without_build(qt_test_scope, jobs):
    page, _catalog = show(qt_test_scope, jobs)
    page.kind.setCurrentIndex(1)
    settle(qt_test_scope, lambda: page._task is None)
    page.items.setCurrentItem(page.items.topLevelItem(0))
    plan = object()
    page.remember_package_preview(plan, "synthetic-package")
    page._dataset_training_active = True
    page.set_planning(True, "Previewing package")
    previews = []
    def start_preview(candidate, destination):
        previews.append((candidate, destination))
        dataset._training_package_task = object()
    dataset = SimpleNamespace(_training_candidate_task=None, _training_package_task=None,
                              _training_candidate_plan=plan,
                              _start_training_package_preview=start_preview,
                              header=SimpleNamespace(status=QLabel("Training package work stopped")))
    shell = SimpleNamespace(training_page=page, dataset_page=dataset)
    page.retry_package_requested.connect(lambda: retry_training_package(shell))
    sync_training_progress(shell)
    assert page.retry_package_button.isVisible() and page.retry_package_button.isEnabled()
    assert "Correct the issue shown" in page.status.text()
    assert not page._planning
    QTest.mouseClick(page.retry_package_button, Qt.LeftButton)
    settle(qt_test_scope, lambda: page._task is None)
    assert previews == [(plan, "synthetic-package")]
    page.request_background_shutdown()
    assert page._package_retry_intent is None


def test_navigation_keeps_exact_unsaved_review_and_settings(qt_test_scope, jobs):
    page, _ = show(qt_test_scope, jobs)
    review = QDialog()
    setting = QLineEdit("exact override", review)
    completed = []
    assert page.retain_review(review, completed.append)
    page.show_overview()
    page.hide()
    page.show()
    page.models_button.click()
    page.setup_button.click()
    page.show_review()
    assert page._review is review and setting.text() == "exact override"
    assert not completed
    assert not page.retain_review(QDialog(page), completed.append)
    review.accept()
    assert completed == [QDialog.Accepted]
    assert page._review is None


def test_empty_search_and_error_are_distinct(qt_test_scope, jobs):
    catalog = Catalog()
    catalog.rows = ()
    page, _ = show(qt_test_scope, jobs, catalog)
    assert page.empty.isVisible()
    assert page.empty_dataset_button.isVisible()
    assert not page.dataset_button.isVisible()
    assert not page.pagination.isVisible()
    assert not page.scope.isVisible()
    assert not page.open_button.isVisible()
    assert not page.status.text()
    assert page.package_button.isVisible()
    assert page.package_recovery_button.isVisible()
    page.search.setText("missing")
    page.refresh()
    settle(qt_test_scope, lambda: page._task is None)
    assert "matching" in page.empty.title_label.text()
    assert not page.empty_dataset_button.isVisible()
    assert page.dataset_button.isVisible()
    assert not page.pagination.isVisible()
    assert not page.scope.isVisible()
    assert not page.open_button.isVisible()
    catalog.failure = "Saved collections unavailable. Recover in Dataset."
    page.refresh()
    settle(qt_test_scope, lambda: page._task is None)
    assert not page.empty.isVisible()
    assert "unavailable" in page.status.text()
    assert not page.open_button.isEnabled()


def test_pagination_is_shown_only_when_another_page_exists(qt_test_scope, jobs):
    class MultiPageCatalog(Catalog):
        def page(self, **kwargs):
            self.calls.append((get_ident(), kwargs))
            return SimpleNamespace(rows=self.rows, total=101, offset=kwargs["offset"],
                                   next_offset=100, issues=())

    page, _ = show(qt_test_scope, jobs, MultiPageCatalog())
    assert page.pagination.isVisible()
    assert page.next_button.isEnabled()


def test_dataset_return_refreshes_saved_collections_without_manual_refresh(qt_test_scope, jobs):
    catalog = Catalog()
    catalog.rows = ()
    page, _ = show(qt_test_scope, jobs, catalog)
    assert page.empty.isVisible()
    page.refresh_collections_on_return()
    page.hide()
    catalog.rows = (SimpleNamespace(key="new", name="New collection", detail="2 saved images", fingerprint="saved", member_count=2),)
    page.show()
    settle(qt_test_scope, lambda: page._task is None and page.items.topLevelItemCount() == 1)
    assert page.items.topLevelItem(0).text(0) == "New collection"
    assert not page.empty.isVisible()
    assert len(catalog.calls) == 2


def test_dataset_return_preserves_context_or_explains_missing_selection(qt_test_scope, jobs):
    page, catalog = show(qt_test_scope, jobs)
    page.search.setText("Character")
    page.refresh()
    settle(qt_test_scope, lambda: page._task is None)
    page.items.setCurrentItem(page.items.topLevelItem(0))
    page.refresh_collections_on_return()
    page.hide()
    catalog.rows = (SimpleNamespace(key="one", name="Character edited", detail="13 images", fingerprint="changed", member_count=13),)
    page.show()
    settle(qt_test_scope, lambda: page._task is None and len(catalog.calls) == 3)
    assert page.search.text() == "Character"
    assert page.items.currentItem().text(0) == "Character edited"
    page.refresh_collections_on_return()
    page.hide()
    catalog.rows = ()
    page.show()
    settle(qt_test_scope, lambda: page._task is None and len(catalog.calls) == 4)
    assert page.items.currentItem() is None
    assert "previously selected" in page.status.text()


def test_cancelled_selected_delivery_never_opens_training(qt_test_scope, jobs):
    page, catalog = show(qt_test_scope, jobs)
    entered, release = Event(), Event()
    def resolve(*_):
        entered.set()
        release.wait(4)
        return catalog.value
    catalog.resolve_collection = resolve
    received = []
    page.collection_requested.connect(received.append)
    page.items.setCurrentItem(page.items.topLevelItem(0))
    page.open_selected()
    assert entered.wait(2)
    page.cancel_check()
    release.set()
    settle(qt_test_scope, lambda: page._task is None)
    assert received == []
    assert "Prepare Training again" in page.status.text()
    assert "Refresh" not in page.status.text()


def test_runs_use_existing_controller_and_page_switch_does_not_stop_them(qt_test_scope, jobs):
    page, _ = show(qt_test_scope, jobs)
    review = QDialog(page)
    review.setWindowTitle("Training run")
    page.controller.reviews = (review,)
    page.controller.workspaceChanged.emit()
    page.open_review_button.click()
    assert page.controller.opened is review
    page.history_button.click()
    assert page.controller.history_calls == 1
    page.hide()
    assert page.controller.reviews == (review,)


def test_workflow_stages_preserve_selection_and_dispatch_existing_owners(qt_test_scope,jobs):
    page,_=show(qt_test_scope,jobs)
    selected=page.items.topLevelItem(0);page.items.setCurrentItem(selected)
    assert [page.stages.tabText(i) for i in range(3)]==['1. Prepare','2. Run','3. Evaluate']
    calls=[];page.controller.evaluation=lambda:calls.append('evaluation')
    page.controller.experiments=lambda:calls.append('experiments')
    page.stages.setCurrentIndex(1)
    assert not page.status.isVisible()  # Prepare-only catalog guidance stays on Prepare.
    page.set_planning(True, "Checking training preparation")
    assert page.status.isVisible()
    page.set_planning(False)
    assert not page.status.isVisible()
    assert {group.title() for group in page.stages.currentWidget().findChildren(QGroupBox)}=={
        'Find or resume a run','Compare saved runs','Import an older review',
    }
    assert page.history_button.isVisible() and not page.open_button.isVisible()
    page.history_button.click();assert page.controller.history_calls==1
    assert page.experiments_button.width()<page.width()/2
    page.experiments_button.click();assert calls==['experiments']
    page.stages.setCurrentIndex(2)
    assert {group.title() for group in page.stages.currentWidget().findChildren(QGroupBox)}=={
        'Visual comparison','Held-out validation',
    }
    assert page.evaluation_button.isVisible() and not page.history_button.isVisible()
    assert page.evaluation_button.width()<page.width()/2
    page.evaluation_button.click();assert calls==['experiments','evaluation']
    page.stages.setCurrentIndex(0)
    assert page.items.currentItem() is selected and page.open_button.isVisible()
    assert page.status.isVisible()


def test_run_experiments_empty_returns_to_prepare_through_visible_action(qt_test_scope, jobs):
    class EmptyIndex:
        def page(self, *, offset=0, limit=100):
            return TrainingRunPage((), 0, offset, None, 'a' * 64)

    shell = QWidget()
    layout = QVBoxLayout(shell)
    shell.stack = QStackedWidget()
    layout.addWidget(shell.stack)
    for _ in range(8):
        shell.stack.addWidget(QWidget())
    shell.navigation = SimpleNamespace(setCurrentRow=shell.stack.setCurrentIndex)
    shell._ensure_page = lambda _index: None
    controller = TrainingWorkflowController(jobs, shell, run_index=EmptyIndex())
    page = TrainingPage(jobs, Catalog(), controller)
    shell.training_page = page
    shell.stack.addWidget(page)
    shell.stack.setCurrentIndex(8)
    qt_test_scope.show(shell, size=(1500, 940))
    settle(qt_test_scope, lambda: page._loaded and page._task is None)
    page.stages.setCurrentIndex(1)
    page.experiments_button.click()
    dialog = next(iter(controller.dialogs))
    settle(qt_test_scope, lambda: dialog._task is None)
    assert dialog.empty_state.isVisible() and dialog.prepare_button.isVisible()
    dialog.prepare_button.click()
    settle(qt_test_scope, lambda: not controller.dialogs)
    assert shell.stack.currentWidget() is page and page.stages.currentIndex() == 0


def test_shell_exit_respects_idle_training_editor_guard_before_other_shutdown():
    from PySide6.QtGui import QCloseEvent
    from qt_app.main_window import TagManagerWindow
    calls=[]
    controller=SimpleNamespace(confirm_editor_close=lambda:calls.append('training') or False)
    shell=SimpleNamespace(state=SimpleNamespace(_training_workflow_controller=controller))
    event=QCloseEvent()
    TagManagerWindow.closeEvent(shell,event)
    assert not event.isAccepted() and calls==['training']


def test_shutdown_waits_for_reader_and_drops_late_dispatch(qt_test_scope, jobs):
    page, catalog = show(qt_test_scope, jobs)
    entered, release = Event(), Event()
    def resolve(*_):
        entered.set()
        release.wait(4)
        return catalog.value
    catalog.resolve_draft = resolve
    page.kind.setCurrentIndex(1)
    settle(qt_test_scope, lambda: page._task is None)
    received = []
    page.draft_requested.connect(received.append)
    page.items.setCurrentItem(page.items.topLevelItem(0))
    page.open_selected()
    assert entered.wait(2)
    assert page.request_background_shutdown()
    release.set()
    settle(qt_test_scope, lambda: not page.has_active_background_work())
    assert received == []


def test_declined_shutdown_restores_visible_review_updates(qt_test_scope, jobs):
    page, _ = show(qt_test_scope, jobs)
    class Unfinished(QDialog):
        def reject(self): pass
    review = Unfinished()
    page.retain_review(review, lambda _: None)
    assert page._review_timer.isActive()
    assert not page.request_background_shutdown()
    assert page._review is review
    assert not page._review_timer.isActive()
    page.resume_after_cancelled_shutdown()
    assert not page._shutdown
    assert page._review_timer.isActive()
    review.accept()


def test_embedded_save_shutdown_waits_and_notifies(qt_test_scope, jobs):
    page, _ = show(qt_test_scope, jobs)
    class Saving(QDialog):
        def reject(self):
            if self._draft_save_task is None: super().reject()
    review = Saving()
    review._draft_save_task = object()
    page.retain_review(review, lambda _: None)
    finished = []
    page.background_work_finished.connect(lambda: finished.append(True))
    assert page.request_background_shutdown()
    assert page._review is review and not finished
    review._draft_save_task = None
    settle(qt_test_scope, lambda: bool(finished))
    page.request_background_shutdown()
    assert page._review is None


def test_package_progress_is_visible_in_training(qt_test_scope, jobs):
    from qt_app.dataset_page import DatasetPage
    from PySide6.QtWidgets import QLabel
    page, _ = show(qt_test_scope, jobs)
    label = QLabel()
    dataset = SimpleNamespace(
        _training_candidate_task=None, _training_package_task=object(),
        _training_package_stage="preview", state=SimpleNamespace(update_long_operation=lambda *args: None),
        header=SimpleNamespace(status=label, set_status=label.setText),
    )
    shell = SimpleNamespace(training_page=page, dataset_page=dataset)
    dataset.window = lambda: shell
    DatasetPage._training_package_progress(dataset, 2, 10, "Reviewing captions")
    assert page._planning
    assert "2 of 10" in page.status.text()
    assert page.cancel_training_button.isVisible()


def test_failed_lazy_dataset_preparation_unlocks_training(qt_test_scope, jobs):
    from qt_app.main_window import TagManagerWindow
    page, _ = show(qt_test_scope, jobs)
    page.set_planning(True, "Opening Dataset…")
    shell = SimpleNamespace(
        training_page=page, _dataset_page_task=None, _dataset_page_preparation=object(),
        _pending_dataset_page_actions=[lambda: None],
        _dataset_loading_placeholder=lambda: None,
        statusBar=lambda: SimpleNamespace(showMessage=lambda *args: None),
    )
    TagManagerWindow._dataset_page_preparation_failed(shell, None, "Synthetic failure")
    assert not page._planning and not shell._pending_dataset_page_actions
    assert "Retry" in page.status.text()


def test_unrelated_dataset_completion_preserves_training_status(qt_test_scope, jobs):
    from qt_app.training_workspace import sync_training_progress
    from PySide6.QtWidgets import QLabel
    page, _ = show(qt_test_scope, jobs)
    dataset = SimpleNamespace(_training_candidate_task=None, _training_package_task=None,
                              header=SimpleNamespace(status=QLabel("Unrelated Dataset scan complete")))
    page.status.setText("Saved draft changed. Reload it before continuing.")
    sync_training_progress(SimpleNamespace(training_page=page, dataset_page=dataset))
    assert page.status.text() == "Saved draft changed. Reload it before continuing."


def test_training_progress_releases_status_ownership_once(qt_test_scope, jobs):
    from qt_app.training_workspace import sync_training_progress
    from PySide6.QtWidgets import QLabel
    page, _ = show(qt_test_scope, jobs)
    status = QLabel("Verifying package")
    dataset = SimpleNamespace(_training_candidate_task=None, _training_package_task=object(),
                              header=SimpleNamespace(status=status))
    shell = SimpleNamespace(training_page=page, dataset_page=dataset)
    sync_training_progress(shell)
    assert page._planning and not page.refresh_button.isEnabled()
    dataset._training_package_task = None
    status.setText("Training package verified")
    sync_training_progress(shell)
    assert not page._planning and page.status.text() == "Training package verified"
    status.setText("Unrelated Dataset operation finished")
    sync_training_progress(shell)
    assert page.status.text() == "Training package verified"


def test_open_package_uses_explicit_selection_and_preserves_cancel(qt_test_scope, jobs, monkeypatch):
    from qt_app import training_page
    page, _ = show(qt_test_scope, jobs)
    chosen = []
    page.package_requested.connect(chosen.append)
    monkeypatch.setattr(training_page.QFileDialog, "getExistingDirectory", lambda *_: "")
    page.package_button.click()
    assert not chosen
    monkeypatch.setattr(training_page.QFileDialog, "getExistingDirectory", lambda *_: "D:/synthetic/package")
    page.package_button.click()
    assert chosen == ["D:/synthetic/package"]
    review = QDialog()
    page.retain_review(review, lambda _: None)
    page.open_package()
    assert chosen == ["D:/synthetic/package"] and not page.package_button.isEnabled()
    review.reject()
