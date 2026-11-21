"""Training's existing-package action uses Dataset's exact byte verifier."""

from __future__ import annotations

import json
import threading
import time
from pathlib import Path
from types import SimpleNamespace

from PIL import Image
import pytest
from PySide6.QtCore import QObject, QThreadPool, Signal
from PySide6.QtWidgets import QFileDialog, QLabel, QPushButton, QWidget

from core import (
    ImageRecord, LibraryImageIdentity, TagDatabase,
    TrainingCandidateSelectionService, TrainingGoal, TrainingPackageService,
    TrainingPermissionDisposition,
)
from core.background_jobs import BackgroundJobManager
from core.training_workspace import TrainingWorkspace
import core.training_package as package_module
from qt_app import dataset_page as dataset_module
from qt_app import training_workspace as bridge
from qt_app.training_page import TrainingPage
from qt_app.training_package_dialog import TrainingPackageResultDialog


def _package_plan(tmp_path: Path):
    image = tmp_path / "library" / "hero.png"
    image.parent.mkdir()
    Image.new("RGBA", (768, 896), (40, 80, 120, 220)).save(image)
    record = ImageRecord(image)
    record.annotation.sdxl_tags = ["hero", "portrait"]
    record.modified = True
    record.save_sidecar(force=True)
    selection = TrainingCandidateSelectionService(TagDatabase(tmp_path / "tags.json"))
    plan = selection.plan(
        (image,), TrainingGoal(
            "Teach hero", kind="character", base_model_id="sha256:" + "a" * 64,
        ), identities={image: LibraryImageIdentity("synthetic", image.name)},
    )
    plan = selection.apply_permission_disposition(
        plan, TrainingPermissionDisposition(
            "proceed", "Reviewed this exact synthetic scope.", True,
        ),
    )
    destination = tmp_path / "exports" / "hero-package"
    destination.parent.mkdir()
    service = TrainingPackageService(TagDatabase(tmp_path / "tags.json"))
    package = service.preview(plan, destination)
    assert package.ready, package.issues
    return service, package


def _existing_package(tmp_path: Path) -> Path:
    service, package = _package_plan(tmp_path)
    result = service.apply(package, package.decision.execution())
    assert result.verification is not None and result.verification.valid
    return package.destination


def _interrupted_package(tmp_path: Path, monkeypatch):
    service, package = _package_plan(tmp_path)
    original = package_module._rename_directory_no_replace
    monkeypatch.setattr(
        package_module, "_rename_directory_no_replace",
        lambda *_args: (_ for _ in ()).throw(OSError("synthetic promotion interruption")),
    )
    try:
        result = service.apply(package, package.decision.execution())
    finally:
        monkeypatch.setattr(package_module, "_rename_directory_no_replace", original)
    assert result.status == "recovery_required" and result.recovery_receipt is not None
    return service, package, result


def _export_bytes(parent: Path):
    return {
        path.relative_to(parent): path.read_bytes()
        for path in parent.rglob("*") if path.is_file()
    }


def test_recovery_preview_is_exact_read_only_and_requires_rebuilt_candidate(
    tmp_path, monkeypatch,
):
    service, package, interrupted = _interrupted_package(tmp_path, monkeypatch)
    receipt = interrupted.recovery_receipt
    before = _export_bytes(package.destination.parent)

    preview = service.preview_recovery(receipt)

    assert preview.status == "recovery_required"
    assert preview.destination == package.destination
    assert preview.recovery_receipt == receipt
    assert preview.verification is not None and preview.verification.valid
    assert preview.verification.manifest["candidate_plan"] == package.candidate_manifest
    assert "staged_complete" in " ".join(preview.issues)
    assert "rebuilding the exact candidate plan" in " ".join(preview.issues)
    assert _export_bytes(package.destination.parent) == before
    assert not package.destination.exists()
    assert service.recover(receipt).status == "recovery_required"
    assert _export_bytes(package.destination.parent) == before


def test_recovery_choices_name_only_valid_active_receipts_in_selected_folder(
    tmp_path, monkeypatch,
):
    service, package, interrupted = _interrupted_package(tmp_path, monkeypatch)
    parent = package.destination.parent
    before = _export_bytes(parent)
    (parent / ".unrelated.collectigen-00000000000000000000000000000000.recovery.json").write_text(
        "{not a receipt", encoding="utf-8",
    )
    choices = service.recovery_choices(parent)
    assert [(choice.destination_name, choice.status, choice.receipt) for choice in choices] == [
        ("hero-package", "staged_complete", interrupted.recovery_receipt),
    ]
    assert service.recovery_choices(tmp_path / "another-folder") == ()
    assert _export_bytes(parent) == {
        **before,
        Path(".unrelated.collectigen-00000000000000000000000000000000.recovery.json"):
        b"{not a receipt",
    }
    with pytest.raises(InterruptedError, match="cancelled"):
        service.recovery_choices(parent, should_cancel=lambda: True)


@pytest.mark.parametrize(
    "mutation", ("malformed", "parent", "terminal", "stage", "redirected", "redirected_manifest"),
)
def test_recovery_preview_disables_corrupt_unsafe_or_finalized_receipt(
    tmp_path, monkeypatch, mutation,
):
    service, package, interrupted = _interrupted_package(tmp_path, monkeypatch)
    receipt = interrupted.recovery_receipt
    original_bytes = receipt.read_bytes()
    payload = json.loads(original_bytes)
    if mutation == "malformed":
        receipt.write_bytes(b"{bad")
    elif mutation == "parent":
        payload["destination_parent_state"]["resolved_sha256"] = "0" * 64
        receipt.write_bytes(package_module._json_bytes(payload))
    elif mutation == "terminal":
        payload["status"] = "complete"
        payload["result"] = "a" * 64
        receipt.write_bytes(package_module._json_bytes(payload))
    elif mutation == "stage":
        payload["manifest_sha256"] = "0" * 64
        receipt.write_bytes(package_module._json_bytes(payload))
    else:
        original_redirected = package_module._is_redirected
        redirected_path = (
            receipt if mutation == "redirected" else
            receipt.parent / payload["staging_name"] / package_module.MANIFEST_NAME
        )
        monkeypatch.setattr(
            package_module, "_is_redirected",
            lambda path: Path(path) == redirected_path or original_redirected(path),
        )
    before = _export_bytes(package.destination.parent)

    preview = service.preview_recovery(receipt)

    assert preview.status == "failed"
    assert preview.recovery_receipt is None
    assert preview.issues
    assert _export_bytes(package.destination.parent) == before
    assert not package.destination.exists()


def test_compare_cancellation_reaches_second_verification(tmp_path, monkeypatch):
    destination = _existing_package(tmp_path)
    service = TrainingPackageService()
    original_verify = service.verify
    state = {"calls": 0, "cancel": False}

    def verifying(*args, **kwargs):
        assert kwargs["should_cancel"] is not None
        state["calls"] += 1
        result = original_verify(*args, **kwargs)
        if state["calls"] == 1:
            state["cancel"] = True
        return result

    monkeypatch.setattr(service, "verify", verifying)
    with pytest.raises(InterruptedError):
        service.compare(
            destination, destination,
            should_cancel=lambda: state["cancel"],
        )
    assert state["calls"] == 2


def _deny_redirected_manifest_read(monkeypatch, manifest):
    original_redirected = package_module._is_redirected
    original_read_bytes = Path.read_bytes
    monkeypatch.setattr(
        package_module, "_is_redirected",
        lambda path: Path(path) == manifest or original_redirected(path),
    )

    def read_bytes(path):
        if path == manifest:
            pytest.fail("redirected manifest was read before rejection")
        return original_read_bytes(path)

    monkeypatch.setattr(Path, "read_bytes", read_bytes)


def test_verifier_rejects_redirected_manifest_before_read(tmp_path, monkeypatch):
    destination = _existing_package(tmp_path)
    manifest = destination / package_module.MANIFEST_NAME
    with monkeypatch.context() as patcher:
        _deny_redirected_manifest_read(patcher, manifest)
        verification = TrainingPackageService().verify(destination)
    assert not verification.valid
    assert "redirected" in " ".join(verification.issues)


@pytest.mark.parametrize("phase", ("staged_complete", "promoted"))
def test_recovery_rejects_redirected_manifest_before_read_or_mutation(
    tmp_path, monkeypatch, phase,
):
    if phase == "staged_complete":
        service, package, interrupted = _interrupted_package(tmp_path, monkeypatch)
        receipt = interrupted.recovery_receipt
        payload = json.loads(receipt.read_text(encoding="utf-8"))
        manifest = receipt.parent / payload["staging_name"] / package_module.MANIFEST_NAME
        destination = package.destination
    else:
        destination = _existing_package(tmp_path)
        service = TrainingPackageService()
        receipt = next(destination.parent.glob("*.recovery.json"))
        payload = json.loads(receipt.read_text(encoding="utf-8"))
        payload["status"] = "promoted"
        payload["result"] = ""
        receipt.write_bytes(package_module._json_bytes(payload))
        manifest = destination / package_module.MANIFEST_NAME
    before = _export_bytes(destination.parent)
    with monkeypatch.context() as patcher:
        _deny_redirected_manifest_read(patcher, manifest)
        result = service.recover(receipt)
    assert result.status == "recovery_required"
    assert _export_bytes(destination.parent) == before


class Controller(QObject):
    workspaceChanged = Signal()

    def open_reviews(self):
        return ()

    def show_review(self, _dialog):
        return False

    def history(self):
        pass


class DatasetProbe(QWidget):
    _start_training_package_verify = dataset_module.DatasetPage._start_training_package_verify
    _start_training_package_recovery_preview = dataset_module.DatasetPage._start_training_package_recovery_preview
    _training_package_result_complete = dataset_module.DatasetPage._training_package_result_complete
    _finish_training_package_task = dataset_module.DatasetPage._finish_training_package_task
    _training_package_cancelled = dataset_module.DatasetPage._training_package_cancelled
    _training_package_failed = dataset_module.DatasetPage._training_package_failed

    def __init__(self, service):
        super().__init__()
        self._training_package_service = service
        self._training_package_task = None
        self._training_package_stage = ""
        self._training_package_plan = None
        self._training_candidate_task = None
        self._shutdown_requested = False
        self.pool = QThreadPool(self)
        status = QLabel(self)
        self.header = SimpleNamespace(
            status=status, set_status=lambda text: status.setText(text),
        )
        self.state = SimpleNamespace(
            begin_long_operation=lambda *_args: (True, ""),
            finish_long_operation=lambda *_args: None,
            jobs=BackgroundJobManager(),
        )
        self.cancel_projection_button = QWidget(self)
        self.training_execution_workflow = SimpleNamespace(prepare=lambda *args: self.prepared.append(args))
        self.prepared = []
        self.result_reviews = []
        self.shell = None

    def window(self):
        return self.shell or self

    def update_selection_controls(self):
        pass

    def cancel_data_task(self):
        self._training_package_task.cancel()

    def _notify_background_work_finished(self):
        dataset_module.DatasetPage._sync_training_workspace(self)


def _shell(qt_test_scope, tmp_path, service):
    jobs = BackgroundJobManager()
    catalog = TrainingWorkspace(
        concept_store_path=tmp_path / "collections.json",
        draft_store_path=tmp_path / "drafts.json",
    )
    page = TrainingPage(jobs, catalog, Controller())
    dataset = DatasetProbe(service)
    pending = []
    shell = SimpleNamespace(
        navigation=SimpleNamespace(setCurrentRow=lambda _row: None),
        stack=SimpleNamespace(currentIndex=lambda: 8),
        _ensure_page=lambda _index: None,
        _queue_dataset_page_action=lambda callback: pending.append(callback) or True,
        training_page=page, dataset_page=dataset,
    )
    dataset.shell = shell
    page.package_requested.connect(lambda destination: bridge.open_training_package(shell, destination))
    page.package_recovery_requested.connect(
        lambda receipt: bridge.open_training_package(shell, receipt, recovery=True),
    )
    page.cancel_training_requested.connect(lambda: bridge._cancel_training(shell))
    qt_test_scope.show(page, size=(1500, 900))
    _settle(qt_test_scope, lambda: page._task is None and page._loaded)
    return page, dataset, pending, jobs


def _settle(scope, ready, timeout=8):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        scope.settle(2)
        if ready():
            return
        time.sleep(0.005)
    assert ready()


def test_reopened_package_reuses_exact_verifier_and_blocks_invalid_trainer_handoff(
    qt_test_scope, monkeypatch, tmp_path,
):
    destination = _existing_package(tmp_path)
    before = {path.relative_to(destination): path.read_bytes()
              for path in destination.rglob("*") if path.is_file()}
    service = TrainingPackageService(TagDatabase(tmp_path / "reopen-tags.json"))
    monkeypatch.setattr(service, "preview", lambda *_a, **_k: pytest.fail("reopen replanned"))
    monkeypatch.setattr(service, "apply", lambda *_a, **_k: pytest.fail("reopen rebuilt"))
    page, dataset, pending, jobs = _shell(qt_test_scope, tmp_path, service)

    def result_exec(dialog):
        dataset.result_reviews.append(dialog)
        assert dialog.trainer_preview_button.isEnabled() == dialog.result.verification.valid
        # Even an unexpected trainer action cannot bypass an invalid verification.
        dialog.action = "trainer_preview"
        return 1

    monkeypatch.setattr(TrainingPackageResultDialog, "exec", result_exec)

    class AdapterReview:
        def __init__(self, verification, registry, _jobs, _parent):
            assert verification.valid
            self.registry = registry
            self.selected_recipe = "synthetic selected recipe"
            self.action = "local_training"

        def exec(self):
            return 1

    monkeypatch.setattr(dataset_module, "ModelResourceRegistry", lambda _path: object())
    from qt_app import training_adapter_preview_dialog as adapter_module
    monkeypatch.setattr(
        adapter_module, "TrainingAdapterPreviewDialog", AdapterReview,
    )

    def choose(path):
        monkeypatch.setattr(QFileDialog, "getExistingDirectory", lambda *_a: str(path))
        page.package_button.click()
        assert len(pending) == 1
        assert pending.pop(0)()
        _settle(qt_test_scope, lambda: dataset._training_package_task is None and not page._planning)
        assert dataset.result_reviews
        return dataset.result_reviews[-1].result

    try:
        verified = choose(destination)
        assert verified.status == "current"
        assert verified.verification.valid
        assert len(dataset.prepared) == 1
        assert dataset.prepared[0][0].package_fingerprint == verified.verification.package_fingerprint
        assert before == {path.relative_to(destination): path.read_bytes()
                          for path in destination.rglob("*") if path.is_file()}

        verified.manifest_path.write_bytes(b"{corrupt")
        corrupt = choose(destination)
        assert corrupt.status == "failed" and not corrupt.verification.valid
        assert len(dataset.prepared) == 1

        missing = choose(tmp_path / "exports" / "removed-package")
        assert missing.status == "failed" and not missing.verification.valid
        assert len(dataset.prepared) == 1
    finally:
        page.close()
        dataset.pool.waitForDone(5000)
        dataset.state.jobs.shutdown()
        jobs.shutdown()


def test_cancel_before_deferred_dataset_readiness_starts_no_verification(
    qt_test_scope, monkeypatch, tmp_path,
):
    service = TrainingPackageService(TagDatabase(tmp_path / "tags.json"))
    page, dataset, pending, jobs = _shell(qt_test_scope, tmp_path, service)
    monkeypatch.setattr(QFileDialog, "getExistingDirectory", lambda *_a: str(tmp_path / "selected"))
    try:
        page.package_button.click()
        assert len(pending) == 1 and page._planning
        page.cancel_training_requested.emit()
        assert not page._planning
        assert pending.pop(0)() is False
        assert dataset._training_package_task is None
        assert not dataset.result_reviews and not dataset.prepared
    finally:
        page.close()
        dataset.pool.waitForDone(5000)
        dataset.state.jobs.shutdown()
        jobs.shutdown()


def test_fresh_dataset_service_reopens_existing_package_without_replanning(
    qt_test_scope, monkeypatch, tmp_path,
):
    destination = _existing_package(tmp_path)
    before = _export_bytes(destination.parent)
    monkeypatch.setattr(
        TrainingPackageService, "preview",
        lambda *_a, **_k: pytest.fail("reopen replanned"),
    )
    monkeypatch.setattr(
        TrainingPackageService, "apply",
        lambda *_a, **_k: pytest.fail("reopen rebuilt"),
    )
    page, dataset, pending, jobs = _shell(qt_test_scope, tmp_path, None)
    monkeypatch.setattr(QFileDialog, "getExistingDirectory", lambda *_a: str(destination))

    def review(dialog):
        dataset.result_reviews.append(dialog)
        return 0

    monkeypatch.setattr(TrainingPackageResultDialog, "exec", review)
    try:
        page.package_button.click()
        assert len(pending) == 1 and pending.pop(0)()
        _settle(qt_test_scope, lambda: dataset._training_package_task is None and not page._planning)
        assert isinstance(dataset._training_package_service, TrainingPackageService)
        assert dataset.result_reviews[-1].result.status == "current"
        assert dataset.result_reviews[-1].result.verification.valid
        assert not dataset.prepared
        assert _export_bytes(destination.parent) == before
    finally:
        page.close()
        dataset.pool.waitForDone(5000)
        dataset.state.jobs.shutdown()
        jobs.shutdown()


def test_training_recovery_button_reviews_exact_receipt_without_reusing_plan(
    qt_test_scope, monkeypatch, tmp_path,
):
    _service, package, interrupted = _interrupted_package(tmp_path, monkeypatch)
    receipt = interrupted.recovery_receipt
    before = _export_bytes(package.destination.parent)
    page, dataset, pending, jobs = _shell(qt_test_scope, tmp_path, None)
    dataset._training_package_plan = object()
    monkeypatch.setattr(QFileDialog, "getExistingDirectory", lambda *_a: str(package.destination.parent))

    def review(dialog):
        dataset.result_reviews.append(dialog)
        assert not dialog.recover_button.isHidden()
        assert not dialog.recover_button.isEnabled()
        assert not dialog.find_draft_button.isHidden() and dialog.find_draft_button.isEnabled()
        assert "related saved draft" in dialog.guidance.text()
        assert not dialog.trainer_preview_button.isEnabled()
        return 0

    monkeypatch.setattr(TrainingPackageResultDialog, "exec", review)
    try:
        page.package_recovery_button.click()
        finder = page._recovery_finder
        assert finder is not None and finder.isVisible()
        assert not finder.review_button.isEnabled()
        finder.folder_button.click()
        _settle(qt_test_scope, lambda: page._task is None and finder.items.topLevelItemCount() == 1)
        assert finder.items.currentItem().text(0) == package.destination.name
        assert finder.items.currentItem().text(1) == "Files staged; review needed"
        assert not finder.exact_path.isVisible()
        finder.exact_button.click()
        assert finder.exact_path.text() == str(receipt)
        assert _export_bytes(package.destination.parent) == before
        finder.review_button.click()
        assert page._recovery_finder is None
        assert len(pending) == 1 and pending.pop(0)()
        assert dataset._training_package_plan is None
        _settle(qt_test_scope, lambda: dataset._training_package_task is None and not page._planning)
        assert isinstance(dataset._training_package_service, TrainingPackageService)
        result = dataset.result_reviews[-1].result
        assert result.status == "recovery_required"
        assert result.recovery_receipt == receipt
        assert result.destination == package.destination
        assert "rebuilding the exact candidate plan" in " ".join(result.issues)
        assert _export_bytes(package.destination.parent) == before
        assert not dataset.prepared
    finally:
        page.close()
        dataset.pool.waitForDone(5000)
        dataset.state.jobs.shutdown()
        jobs.shutdown()


def test_training_recovery_finder_empty_location_keeps_exact_receipt_escape(
    qt_test_scope, monkeypatch, tmp_path,
):
    service = TrainingPackageService()
    page, dataset, pending, jobs = _shell(qt_test_scope, tmp_path, service)
    empty = tmp_path / "empty-exports"
    empty.mkdir()
    monkeypatch.setattr(QFileDialog, "getExistingDirectory", lambda *_a: str(empty))
    try:
        page.package_recovery_button.click()
        finder = page._recovery_finder
        assert finder.isVisible()
        assert not finder.items.isVisible()
        assert not finder.review_button.isVisible()
        finder.folder_button.click()
        _settle(qt_test_scope, lambda: page._task is None and "No interrupted packages" in finder.status.text())
        assert not finder.items.isVisible()
        assert not finder.review_button.isVisible()
        assert finder.browse_receipt_button.isEnabled()
        finder.close_button.click()
        assert page._recovery_finder is None
        assert not pending
        assert list(empty.iterdir()) == []
    finally:
        page.close()
        dataset.pool.waitForDone(5000)
        dataset.state.jobs.shutdown()
        jobs.shutdown()


def test_training_recovery_finder_refuses_receipt_changed_after_listing(
    qt_test_scope, monkeypatch, tmp_path,
):
    _service, package, interrupted = _interrupted_package(tmp_path, monkeypatch)
    page, dataset, pending, jobs = _shell(qt_test_scope, tmp_path, None)
    monkeypatch.setattr(QFileDialog, "getExistingDirectory", lambda *_a: str(package.destination.parent))
    results = []
    monkeypatch.setattr(TrainingPackageResultDialog, "exec",
                        lambda dialog: results.append(dialog.result) or 0)
    try:
        page.package_recovery_button.click()
        finder = page._recovery_finder
        finder.folder_button.click()
        _settle(qt_test_scope, lambda: page._task is None and finder.items.topLevelItemCount() == 1)
        interrupted.recovery_receipt.write_bytes(b"{changed after listing")
        changed = _export_bytes(package.destination.parent)
        finder.review_button.click()
        assert len(pending) == 1 and pending.pop(0)()
        _settle(qt_test_scope, lambda: bool(results) and dataset._training_package_task is None
                and not page._planning)
        assert results[0].status == "failed"
        assert "Recovery is unavailable" in " ".join(results[0].issues)
        assert _export_bytes(package.destination.parent) == changed
    finally:
        page.close()
        dataset.pool.waitForDone(5000)
        dataset.state.jobs.shutdown()
        jobs.shutdown()


@pytest.mark.parametrize("incomplete",[False,True],ids=["publication","cleanup"])
def test_training_shell_finds_interrupted_package_by_location_then_reviews_exact_receipt(
    qt_test_scope, monkeypatch, tmp_path,incomplete,
):
    import os

    from PySide6.QtCore import Qt, QTimer
    from PySide6.QtTest import QTest

    from core import TrainingPlanDraftStore, paths
    from core import settings as settings_module
    from core.settings import AppSettings
    from qt_app.main_window import TagManagerWindow

    if incomplete:
        _service,package=_package_plan(tmp_path)
        operation_id="e"*32
        stage=_service._stage_path(package.destination,operation_id); stage.mkdir()
        package_module.write_verified_json(stage/".collectigen-owned-staging.json",
            _service._marker_payload(operation_id,package.destination.name))
        (stage/"incomplete.bin").write_bytes(b"synthetic unfinished copy")
        receipt=_service._receipt_path(package.destination,operation_id)
        package_module.write_verified_json(receipt,
            _service._recovery_payload(package,operation_id,stage,"staging"))
        interrupted=_service.preview_recovery(receipt)
    else:
        _service, package, interrupted = _interrupted_package(tmp_path, monkeypatch)
    source_before=_export_bytes(tmp_path/"library")
    saved = TrainingPlanDraftStore(tmp_path / "drafts.json").save_plan(
        package.candidate_plan,"Exact hero draft",
    ).draft
    before = _export_bytes(package.destination.parent)
    monkeypatch.setenv("TAG_MANAGER_UI_TEST", "1")
    monkeypatch.setattr(paths, "USER_DATA_DIR", tmp_path)
    monkeypatch.setattr(dataset_module, "USER_DATA_DIR", tmp_path)
    monkeypatch.setattr(paths, "TRAINING_PLAN_DRAFTS_PATH", tmp_path / "drafts.json")
    monkeypatch.setattr(dataset_module, "TRAINING_PLAN_DRAFTS_PATH", tmp_path / "drafts.json")
    settings_path = tmp_path / "settings.json"
    monkeypatch.setattr(settings_module, "DEFAULT_SETTINGS_PATH", settings_path)
    settings = AppSettings()
    settings.restore_last_dataset = False
    settings.check_dependencies_on_startup = False
    settings.check_updates_on_startup = False
    settings.save(settings_path)

    capture_root = os.environ.get("COLLECTIGEN_TRAINING_RECOVERY_CAPTURE_DIR")
    captures = []
    if capture_root:
        from PySide6.QtGui import QFont, QFontDatabase
        from qt_app.theme import apply_theme
        from tools.test_evidence import claim_output_directory
        import qt_visual_test as visual

        font_root = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
        for name in ("segoeui.ttf", "segoeuib.ttf"):
            assert QFontDatabase.addApplicationFont(str(font_root / name)) >= 0
        qt_test_scope.app.setFont(QFont("Segoe UI", 10))
        theme=os.environ.get("COLLECTIGEN_TRAINING_RECOVERY_CAPTURE_THEME","dark")
        assert theme in {"dark","light"}
        apply_theme(qt_test_scope.app, theme, False)
        output = claim_output_directory(Path(capture_root))
        visual.OUTPUT = output

    def capture(widget, name, width=1920, height=1080):
        if capture_root:
            captures.append(visual.capture(qt_test_scope.app, widget, name, width, height))

    window = qt_test_scope.show(
        TagManagerWindow(settings=settings, genuinely_new_profile=False), size=(1920, 1080),
    )
    training_nav = next(window.navigation.item(index)
                        for index in range(window.navigation.count())
                        if window.navigation.item(index).text() == "Training")
    QTest.mouseClick(window.navigation.viewport(), Qt.LeftButton,
                     pos=window.navigation.visualItemRect(training_nav).center())
    _settle(qt_test_scope, lambda: hasattr(window, "training_page")
            and window.training_page._loaded and window.training_page._task is None)
    page = window.training_page
    capture(window, "01_training_prepare")
    monkeypatch.setattr(QFileDialog, "getExistingDirectory", lambda *_a: str(package.destination.parent))

    QTest.mouseClick(page.package_recovery_button, Qt.LeftButton)
    finder = page._recovery_finder
    assert finder is not None and finder.isVisible()
    capture(finder, "02_choose_location", 720, 240)
    from qt_app.training_page import CoordinatedCallTask
    with monkeypatch.context() as refused_start:
        def refuse(_task):
            raise RuntimeError("Background queue is full; retry after active work finishes")
        refused_start.setattr(CoordinatedCallTask,"start",refuse)
        QTest.mouseClick(finder.folder_button,Qt.LeftButton)
    assert page._task is None
    assert finder.folder_button.isEnabled() and finder.browse_receipt_button.isEnabled()
    assert "queue is full" in finder.status.text()
    assert "Checking this location" not in finder.status.text()
    assert _export_bytes(package.destination.parent)==before
    capture(finder,"02b_search_start_refused",720,240)
    QTest.mouseClick(finder.folder_button, Qt.LeftButton)
    _settle(qt_test_scope, lambda: page._task is None and finder.items.topLevelItemCount() == 1)
    assert finder.items.currentItem().text(0) == package.destination.name
    assert finder.review_button.isEnabled()
    capture(finder, "03_saved_recovery_choice", 720, 440)
    QTest.mouseClick(finder.exact_button, Qt.LeftButton)
    assert finder.exact_path.text() == str(interrupted.recovery_receipt)
    capture(finder, "04_exact_receipt_optional", 720, 440)
    QTest.mouseClick(finder.close_button, Qt.LeftButton)
    assert page._recovery_finder is None
    assert _export_bytes(package.destination.parent) == before

    reviews = []
    review_controls = []
    review_details = []
    timer = qt_test_scope.own_timer(QTimer())
    timer.setInterval(20)

    def close_review():
        dialog = next((item for item in qt_test_scope.app.topLevelWidgets()
                       if isinstance(item, TrainingPackageResultDialog) and item.isVisible()), None)
        if dialog is None:
            return
        timer.stop()
        if incomplete and dialog.result.status=="rolled_back":
            reviews.append(dialog.result)
            capture(dialog,"07_cleanup_complete",800,520)
            QTest.mouseClick(dialog.saved_drafts_button,Qt.LeftButton)
            timer.stop()
            return
        reviews.append(dialog.result)
        review_controls.append((
            dialog.recover_button.isEnabled(), dialog.trainer_preview_button.isVisible(),
            dialog.verify_button.isVisible(), dialog.compare_button.isVisible(),
        ))
        try:
            capture(dialog, "05_cancelled_cleanup_review" if incomplete and len(reviews)==1 else "05_guarded_recovery_review", 800, 520)
            QTest.mouseClick(dialog.details_button, Qt.LeftButton)
            review_details.append(
                str(interrupted.recovery_receipt) in dialog.details_panel.findChildren(QLabel)[0].text()
            )
            capture(dialog, "06_cancelled_cleanup_details" if incomplete and len(reviews)==1 else "06_exact_recovery_details", 800, 520)
        finally:
            if incomplete:
                assert dialog.recover_button.text()=="Remove Incomplete Staging"
                if len(reviews)==1:
                    close=next(button for button in dialog.findChildren(QPushButton) if button.text()=="Close")
                    QTest.mouseClick(close,Qt.LeftButton)
                    timer.stop()
                else:
                    QTest.mouseClick(dialog.recover_button,Qt.LeftButton)
                    timer.start()
            else:
                assert dialog.find_draft_button.isEnabled()
                QTest.mouseClick(dialog.find_draft_button, Qt.LeftButton)
                timer.stop()

    timer.timeout.connect(close_review)
    QTest.mouseClick(page.package_recovery_button, Qt.LeftButton)
    finder = page._recovery_finder
    QTest.mouseClick(finder.folder_button, Qt.LeftButton)
    _settle(qt_test_scope, lambda: page._task is None and finder.items.topLevelItemCount() == 1)
    timer.start()
    QTest.mouseClick(finder.review_button, Qt.LeftButton)
    if incomplete:
        _settle(qt_test_scope,lambda:len(reviews)==1 and not page._planning and window.dataset_page._training_package_task is None)
        assert _export_bytes(package.destination.parent)==before
        QTest.mouseClick(page.package_recovery_button,Qt.LeftButton)
        finder=page._recovery_finder
        QTest.mouseClick(finder.folder_button,Qt.LeftButton)
        _settle(qt_test_scope,lambda:page._task is None and finder.items.topLevelItemCount()==1)
        timer.start()
        QTest.mouseClick(finder.review_button,Qt.LeftButton)
    _settle(qt_test_scope, lambda: bool(reviews) and not page._planning
            and page._task is None and page.kind.currentData() == "drafts"
            and page.items.topLevelItemCount() == 1
            and window.dataset_page._training_package_task is None, timeout=30)
    assert reviews[0].status == "recovery_required"
    assert review_controls == ([(True,False,False,False)]*2 if incomplete else [(False, False, False, False)])
    assert review_details == ([True]*2 if incomplete else [True])
    assert reviews[0].recovery_receipt == interrupted.recovery_receipt
    if not incomplete:
        assert "rebuilding the exact candidate plan" in " ".join(reviews[0].issues)
    assert page.items.topLevelItem(0).data(0, Qt.UserRole).key == saved.draft_id
    assert page.all_drafts_button.isVisible()!=incomplete
    capture(window,"08_saved_drafts_after_cleanup" if incomplete else "07_matching_saved_draft")
    if incomplete:
        assert reviews[-1].status=="rolled_back"
        assert not stage.exists() and not package.destination.exists()
        assert json.loads(receipt.read_text(encoding="utf-8"))["status"]=="rolled_back"
        assert page._review is None and page.items.currentItem() is None
    else:
        assert _export_bytes(package.destination.parent) == before
    assert _export_bytes(tmp_path/"library")==source_before
    if capture_root:
        assert not {item["name"]: item["issues"] for item in captures if item["issues"]}
        from tools.test_evidence import build_test_evidence
        from version import VERSION
        report=build_test_evidence(Path(__file__).resolve().parents[1],VERSION,Path(__file__))
        report.update(scope="training-package-search-recovery",captures=captures)
        (output / "report.json").write_text(json.dumps(report, indent=2),
                                              encoding="utf-8")


def test_training_recovery_cancel_before_start_and_during_receipt_read(
    qt_test_scope, monkeypatch, tmp_path,
):
    _service, package, interrupted = _interrupted_package(tmp_path, monkeypatch)
    receipt = interrupted.recovery_receipt
    before = _export_bytes(package.destination.parent)
    service = TrainingPackageService()
    page, dataset, pending, jobs = _shell(qt_test_scope, tmp_path, service)
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *_a: (str(receipt), ""))
    entered = threading.Event()
    release = threading.Event()
    original_read_text = Path.read_text

    def paused_read(path, *args, **kwargs):
        if path == receipt:
            entered.set()
            assert release.wait(5), "receipt read was not released"
        return original_read_text(path, *args, **kwargs)

    try:
        page.package_recovery_button.click()
        page._recovery_finder.browse_receipt_button.click()
        assert len(pending) == 1
        page.cancel_training_requested.emit()
        assert pending.pop(0)() is False
        assert dataset._training_package_task is None

        monkeypatch.setattr(Path, "read_text", paused_read)
        page.package_recovery_button.click()
        page._recovery_finder.browse_receipt_button.click()
        assert len(pending) == 1 and pending.pop(0)()
        _settle(qt_test_scope, entered.is_set)
        assert dataset._training_package_task is not None
        page.cancel_training_requested.emit()
        release.set()
        _settle(qt_test_scope, lambda: dataset._training_package_task is None and not page._planning)
        assert not dataset.result_reviews and not dataset.prepared
        assert _export_bytes(package.destination.parent) == before
    finally:
        release.set()
        page.close()
        dataset.pool.waitForDone(5000)
        dataset.state.jobs.shutdown()
        jobs.shutdown()
