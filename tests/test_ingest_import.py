from __future__ import annotations

from pathlib import Path
import os
from types import SimpleNamespace
from unittest.mock import Mock, patch
import hashlib
from PIL import Image

import pytest

from core import (
    IngestImportPlanningService,
    LibraryProfile,
    LibraryProfileRegistry,
    LibraryRole,
    MoveHistoryService,
)


def _family(root: Path, name: str, payload: bytes = b"synthetic-image") -> Path:
    root.mkdir(parents=True, exist_ok=True)
    image = root / name
    Image.new("RGB", (8, 8), tuple(hashlib.sha256(payload).digest()[:3])).save(image)
    image.with_suffix(".txt").write_text("synthetic caption", encoding="utf-8")
    image.with_suffix(".tags.json").write_text(
        '{"schema_version":7}\n', encoding="utf-8",
    )
    image.with_suffix(".xmp").write_bytes(b"synthetic xmp")
    return image


def _planner(tmp_path: Path, *, registry=None):
    ingest = tmp_path / "ingest"
    ingest.mkdir()
    registry = registry or LibraryProfileRegistry((
        LibraryProfile.create("Working", tmp_path, LibraryRole.LOCAL_ONLY),
    ))
    moves = MoveHistoryService(tmp_path / "user" / "move_history.json")
    return IngestImportPlanningService(
        ingest,
        library_registry=registry,
        transfers=moves,
    ), moves


def test_retained_generation_import_preserves_source_and_blocks_move(tmp_path):
    planner, moves = _planner(tmp_path)
    planner.preserve_source = True
    image = _family(tmp_path / "generation" / "job", "result.png")
    plan = planner.preview_files([image])
    assert len(plan.ready("copy")) == 1 and not plan.ready("move")
    assert "saved result must remain available for its history and recovery" in plan.action_errors("move")[0]
    transfer = plan.items[0].copy_plan
    moves.copy(image, plan.ingest_root, preview=transfer,
               reason="Add Images: Copy to Ingest", collision_policy="error")
    assert image.exists() and (plan.ingest_root / image.name).exists()
    assert image.with_suffix(".tags.json").exists()


def test_generation_copy_pins_receipt_hashes_through_preview_and_retry(tmp_path):
    from core.generation_execution import GenerationExecutionService, digest
    from test_generation_execution import FakeAdapter, ImmediateJobs, prepared

    service = GenerationExecutionService(tmp_path / "generation", ImmediateJobs())
    receipt = service.submit(FakeAdapter(), prepared(), confirmed=True).result
    handoff = service.verified_ingest_handoff(receipt["job_id"], digest(receipt))
    planner, moves = _planner(tmp_path)
    planner.preserve_source = True
    planner.verified_versions = (handoff,)
    plan = planner.preview_files([handoff.output])
    assert len(plan.ready("copy")) == 1 and not plan.ready("move")
    transfer = plan.ready("copy")[0].copy_plan
    assert dict(transfer.expected_hashes) == dict(handoff.verify())
    sidecar = handoff.output.with_suffix(".tags.json")
    before = sidecar.stat()
    sidecar.write_bytes(b" " * before.st_size)
    os.utime(sidecar, ns=(before.st_atime_ns, before.st_mtime_ns))
    with pytest.raises(RuntimeError, match="verified output identity"):
        moves.copy(handoff.output, plan.ingest_root, preview=transfer,
                   reason="Add Images: Copy to Ingest", collision_policy="error")
    assert not list(plan.ingest_root.iterdir())
    assert "changed" in " ".join(planner.preview_files([handoff.output]).errors)


def test_selected_manager_receipt_opens_pinned_copy_preview(tmp_path, monkeypatch):
    from types import SimpleNamespace
    from core.generation_execution import GenerationExecutionService
    from qt_app.ingest_page import QFileDialog, IngestPage
    from test_generation_execution import FakeAdapter, ImmediateJobs, prepared

    service = GenerationExecutionService(tmp_path / "Manager" / "generation", ImmediateJobs())
    receipt = service.submit(FakeAdapter(), prepared(), confirmed=True).result
    output = Path(receipt["outputs"][0]["path"])
    selected = str(output.with_name("receipt.json"))
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *args: (selected, ""))
    calls = []
    page = SimpleNamespace(
        _batch_task=None,
        _add_images_start_folder=lambda: str(tmp_path),
        _start_ingest_import_preview=lambda *args, **kwargs: calls.append((args, kwargs)),
    )

    IngestPage.choose_manager_generation_result(page)
    (kind, paths), options = calls.pop()
    assert kind == "files" and paths == [output]
    assert options["preserve_source"] and options["ordinary_user_selection"]
    handoff, = options["verified_versions"]
    assert dict(handoff.verify())[str(output)] == receipt["outputs"][0]["sha256"]

    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *args: ("", ""))
    IngestPage.choose_manager_generation_result(page)
    assert calls == []


def test_derivative_copy_pins_receipt_hashes_through_preview_and_apply(tmp_path):
    from dataclasses import asdict
    from core.image_derivatives import DerivativeIngestHandoff, DerivativeStore, preview_resize
    from core.resolution_policy import ResolutionPolicy

    original = tmp_path / "original.png"
    Image.new("RGB", (40, 20), "blue").save(original)
    original.with_suffix(".txt").write_text("caption", encoding="utf-8")
    original.with_suffix(".tags.json").write_text(
        '{"schema_version":6,"review_status":"reviewed","sdxl_tags":["synthetic"]}',
        encoding="utf-8",
    )
    store = DerivativeStore(tmp_path / "protected")
    result = store.execute(preview_resize(original, (80, 40), asdict(ResolutionPolicy())))
    handoff = DerivativeIngestHandoff.from_verified_result(result)
    planner, moves = _planner(tmp_path)
    planner.preserve_source = True
    planner.verified_versions = (handoff,)
    plan = planner.preview_files([handoff.output])
    assert len(plan.ready("copy")) == 1 and not plan.ready("move")
    transfer = plan.ready("copy")[0].copy_plan
    assert dict(transfer.expected_hashes) == dict(handoff.verify())
    caption = handoff.output.with_suffix(".txt")
    before = caption.stat()
    caption.write_bytes(b"changed")  # same size as "caption"
    os.utime(caption, ns=(before.st_atime_ns, before.st_mtime_ns))
    assert (caption.stat().st_size, caption.stat().st_mtime_ns) == (before.st_size, before.st_mtime_ns)
    with pytest.raises(RuntimeError, match="verified output identity"):
        moves.copy(handoff.output, plan.ingest_root, preview=transfer,
                   reason="Add Images: Copy to Ingest", collision_policy="error")
    assert not list(plan.ingest_root.iterdir())
    retried = planner.preview_files([handoff.output])
    assert not retried.ready("copy")
    assert "changed after verification" in " ".join(retried.errors)


def test_exact_selection_preview_keeps_saved_folder_layout_without_rescanning(tmp_path):
    planner, _moves = _planner(tmp_path)
    root = tmp_path / "source"
    first = _family(root / "look-a", "first.png", b"first")
    second = _family(root / "look-b", "second.png", b"second")
    original = planner.preview_folder(root)
    assert {item.source for item in original.ready("copy")} == {first, second}
    _family(root / "look-c", "new.png")

    remaining = planner.preview_exact_selection(
        [second], source_root=root, preserves_subfolders=True,
    )
    assert [item.source for item in remaining.items] == [second]
    assert remaining.ready("copy")[0].destination == planner.ingest_root / "look-b"
    assert [member.target for member in remaining.ready("copy")[0].copy_plan.members][0] == (
        planner.ingest_root / "look-b" / "second.png"
    )
    assert planner.preview_files([second]).items[0].destination == planner.ingest_root


def test_exact_selection_preview_refuses_changed_scope_or_implicit_members(tmp_path):
    planner, _moves = _planner(tmp_path)
    root = tmp_path / "source"
    image = _family(root / "look", "image.png")
    outside = _family(tmp_path / "elsewhere", "other.png")
    for paths, source_root, preserves in (
        ([image, image], root, True),
        ([outside], root, True),
        ([image], None, True),
        ([], root, True),
    ):
        plan = planner.preview_exact_selection(
            paths, source_root=source_root, preserves_subfolders=preserves,
        )
        assert plan.errors and not plan.ready("copy")
    planner.preserve_source = True
    protected = planner.preview_exact_selection(
        [image], source_root=root, preserves_subfolders=True,
    )
    assert "original exact handoff" in protected.errors[0]


def test_unavailable_add_images_review_stays_compact_and_names_recovery(tmp_path, qt_test_scope):
    from core.ingest_import import IngestImportPlan
    from qt_app.ingest_import_dialog import IngestImportPreviewDialog

    plan = IngestImportPlan(tmp_path / "ingest", errors=(
        "This saved result changed after verification. Reload Saved Versions to inspect it.",
    ))
    dialog = qt_test_scope.show(IngestImportPreviewDialog(plan))
    assert dialog.summary.text() == "No images are ready to add."
    assert "Reload Saved Versions" in dialog.error_summary.text()
    assert not dialog.tree.isVisible() and not dialog.action_combo.isVisible()
    assert not dialog.show_exact_paths.isVisible() and not dialog.add_button.isEnabled()
    assert dialog.height() <= 400
    dialog.reject()


def test_image_intake_blocks_disguised_video_and_animation(tmp_path, monkeypatch):
    planner, _moves = _planner(tmp_path)
    source = tmp_path / "source"
    source.mkdir()
    video = source / "disguised.png"
    video.write_bytes(b"\x00\x00\x00\x18ftypisom" + b"0" * 20)
    animation = source / "animated.png"
    Image.new("RGB", (8, 8), "red").save(animation, save_all=True,
        append_images=[Image.new("RGB", (8, 8), "blue")], duration=100, loop=0)
    monkeypatch.setattr("core.ingest_import._sha256", lambda _: pytest.fail("Blocked media was fully hashed"))
    monkeypatch.setattr(planner.transfers, "preview", lambda *a, **k: pytest.fail("Blocked media reached transfer planning"))
    plan = planner.preview_folder(source)
    assert not plan.ready("copy") and not plan.ready("move")
    assert len(plan.blocked("copy")) == 2
    assert not list(planner.ingest_root.iterdir())


def test_import_apply_rechecks_media_after_preview(tmp_path):
    from qt_app.ingest_page import IngestPage
    planner, moves = _planner(tmp_path)
    image = _family(tmp_path / "source", "image.png")
    plan = planner.preview_files([image])
    assert plan.ready("copy")
    image.write_bytes(b"\x00\x00\x00\x18ftypisom" + b"0" * 20)
    results = []
    owner = SimpleNamespace(state=SimpleNamespace(moves=moves),
        _run_batch=lambda operation, label, paths, **kwargs: results.append(operation(paths, lambda *a: None)))
    IngestPage._apply_ingest_import(owner, plan, "copy", True)
    assert results[0]["processed"] == 0 and results[0]["errors"]
    assert not list(planner.ingest_root.iterdir())


def test_ingest_preview_admission_rejects_busy_batch_and_activity_slot(tmp_path, monkeypatch):
    from qt_app import ingest_page as module

    root = tmp_path / "ingest"
    root.mkdir()
    notices = []
    monkeypatch.setattr(module, "show_operation_in_progress",
                        lambda _owner, active: notices.append(active))
    recovery = Mock()
    recovery_notice = Mock()
    attempts = []
    owner = SimpleNamespace(settings=SimpleNamespace(ingest_directory=str(root)),
                            add_images_recovery=recovery,
                            add_images_location_notice=recovery_notice,
                            _batch_task=object(),
                            state=SimpleNamespace(begin_long_operation=lambda *a, **k: (
                                attempts.append((a, k)) or (False, "another activity"))))
    source = tmp_path / "verified-result.png"
    assert module.IngestPage._start_ingest_import_preview(
        owner, "files", [source], preserve_source=True) is False
    assert not attempts
    assert notices == ["Finish or stop the current Ingest batch before opening image work"]
    assert owner._pending_add_images_request == ("files", (source,), True)
    owner._batch_task = None
    assert module.IngestPage._start_ingest_import_preview(
        owner, "files", [source], preserve_source=True) is False
    assert len(attempts) == 1 and notices[-1] == "another activity"
    assert owner._batch_task is None
    assert recovery.show.call_count == 2
    assert recovery_notice.show.call_count == 2
    assert all("no images were imported" in call.args[0].lower()
               for call in recovery_notice.setText.call_args_list)


def test_ingest_preview_retry_reuses_retained_selection(tmp_path, monkeypatch):
    from qt_app import ingest_page as module

    source = tmp_path / "selected.png"
    calls = []
    owner = SimpleNamespace(_pending_add_images_request=("files", (source,), True))
    monkeypatch.setattr(module.IngestPage, "_start_ingest_import_preview",
                        lambda _owner, kind, paths, **kwargs:
                        calls.append((kind, paths, kwargs)) or True)
    assert module.IngestPage._retry_ingest_import_preview(owner) is True
    assert calls == [("files", [source], {"preserve_source": True})]


def test_missing_ingest_location_retains_selection_and_offers_folder_correction(tmp_path, monkeypatch):
    from qt_app import ingest_page as module

    source = tmp_path / "selected.png"
    owner = Mock()
    owner.settings.ingest_directory = str(tmp_path / "missing")
    owner._batch_task = None
    owner._mark_review_task = None
    owner._scan_task = None
    owner._active_editor = None
    owner._history_dialogs = []
    owner._shutdown_requested = False
    monkeypatch.setattr(module.QMessageBox, "information", Mock())
    assert module.IngestPage._start_ingest_import_preview(
        owner, "files", [source], preserve_source=True,
    ) is False
    assert owner._pending_add_images_request == ("files", (source,), True)
    owner.choose_ingest_folder_button.show.assert_called_once_with()
    owner.retry_add_images_button.show.assert_called_once_with()
    owner.state.begin_long_operation.assert_not_called()


def test_missing_ingest_during_preview_retains_exact_selection_without_transfer(tmp_path, monkeypatch):
    from core.ingest_import import IngestImportPlan
    from qt_app import ingest_page as module

    source = tmp_path / "selected.png"
    owner = Mock()
    owner._active_add_images_preview_request = ("files", (source,), True)
    owner._active_add_images_verified_versions = ()
    owner._pending_add_images_request = None
    owner._shutdown_requested = False
    monkeypatch.setattr(module.QMessageBox, "information", Mock())
    monkeypatch.setattr(module, "IngestImportPreviewDialog", Mock(
        side_effect=AssertionError("Unavailable destination must not offer approval")))
    module.IngestPage._ingest_import_preview_complete(owner, IngestImportPlan(
        tmp_path / "missing", errors=("The configured Ingest folder is unavailable.",),
    ))
    assert owner._pending_add_images_request == ("files", (source,), True)
    assert owner._active_add_images_preview_request is None
    owner.choose_ingest_folder_button.show.assert_called_once_with()
    owner.retry_add_images_button.show.assert_called_once_with()
    owner._apply_ingest_import.assert_not_called()


def test_folder_correction_keeps_selection_even_when_editor_closes_unchanged(tmp_path, monkeypatch):
    from qt_app import ingest_page as module
    from qt_app import folder_locations

    source = tmp_path / "selected.png"
    owner = Mock()
    owner._pending_add_images_request = ("files", (source,), True)
    editor = Mock()
    monkeypatch.setattr(folder_locations, "open_folder_locations", editor)
    module.IngestPage._choose_ingest_folder_for_add(owner)
    editor.assert_called_once_with(
        owner, focus="ingest_directory", settings=owner.settings,
        focus_group_only=True,
    )
    assert owner._pending_add_images_request == ("files", (source,), True)
    assert "Retry Add Images Preview" in owner.add_images_location_notice.setText.call_args.args[0]
    owner._apply_ingest_import.assert_not_called()


def test_ingest_preview_admission_succeeds_only_after_worker_start(tmp_path, monkeypatch):
    from qt_app import ingest_page as module

    root = tmp_path / "ingest"
    root.mkdir()
    calls = []
    class Widget:
        def setEnabled(self, *_args): pass
        def setText(self, *_args): pass
        def show(self): pass
    class Signal:
        def connect(self, _callback): pass
    class Task:
        def __init__(self, operation, paths):
            self.signals = SimpleNamespace(progress=Signal(), complete=Signal(), failed=Signal())
            self.paths = paths
    registry = SimpleNamespace(profile_for_path=lambda _path: None)
    settings = SimpleNamespace(ingest_directory=str(root), library_registry=lambda: registry)
    state = SimpleNamespace(begin_long_operation=lambda *a, **k: (True, None), moves=object())
    widget = Widget()
    owner = SimpleNamespace(settings=settings, state=state, _batch_task=None,
        _pending_add_images_request=("folder", (tmp_path / "old",), False),
        _state_scan_generation=0, batch_actions=widget, refresh_button=widget,
        add_images_button=widget, import_external_evidence_button=widget,
        organize_button=widget, batch_progress=widget, cancel_batch_button=widget,
        pool=SimpleNamespace(start=lambda task, priority: calls.append((task, priority))),
        _batch_progress=lambda *_: None, _ingest_import_preview_complete=lambda *_: None,
        _batch_failed=lambda *_: None)
    monkeypatch.setattr(module, "_set_ingest_footer_activity", lambda *_: None)
    monkeypatch.setattr(module, "set_progress_bar", lambda *_args, **_kwargs: None)
    monkeypatch.setattr(module, "IngestImportPlanningService", lambda *args, **kwargs: (
        calls.append((args, kwargs)) or object()))
    monkeypatch.setattr(module, "_BatchTask", Task)
    source = tmp_path / "verified-result.png"
    assert module.IngestPage._start_ingest_import_preview(
        owner, "files", [source], preserve_source=True) is True
    assert calls[0][1]["preserve_source"] is True
    assert calls[1] == (owner._batch_task, -1)
    assert owner._pending_add_images_request is None
    assert owner._active_add_images_preview_request == ("files", (source,), True)


@pytest.mark.parametrize("failure_at", ["planner", "worker"])
def test_ingest_preview_launch_failure_releases_activity_for_retry(tmp_path, monkeypatch, failure_at):
    from qt_app import ingest_page as module

    root = tmp_path / "ingest"
    root.mkdir()
    owner = Mock()
    owner.settings.ingest_directory = str(root)
    owner.state.begin_long_operation.return_value = (True, None)
    owner._batch_task = None
    owner._mark_review_task = None
    owner._scan_task = None
    owner._active_editor = None
    owner._history_dialogs = []
    owner._state_scan_generation = 0
    owner._shutdown_requested = False
    owner._finish_preparation_editor.return_value = None
    owner._batch_failed = lambda message: module.IngestPage._batch_failed(owner, message)
    monkeypatch.setattr(module, "_set_ingest_footer_activity", lambda *_: None)
    monkeypatch.setattr(module, "set_progress_bar", lambda *a, **k: None)
    monkeypatch.setattr(module, "_BatchTask", Mock(return_value=Mock()))
    planner = Mock()
    if failure_at == "planner":
        planner.side_effect = RuntimeError("synthetic planner failure")
    else:
        owner.pool.start.side_effect = RuntimeError("synthetic worker failure")
    monkeypatch.setattr(module, "IngestImportPlanningService", planner)
    monkeypatch.setattr(module.QMessageBox, "critical", Mock())

    assert module.IngestPage._start_ingest_import_preview(
        owner, "files", [tmp_path / "verified.png"], preserve_source=True) is False
    owner.state.finish_long_operation.assert_called_once_with("ingest")
    assert owner._batch_task is None and owner._batch_completion_context == ""
    assert owner._pending_add_images_request == ("files", (tmp_path / "verified.png",), True)
    assert owner._active_add_images_preview_request is None
    owner.retry_add_images_button.show.assert_called_once_with()
    owner.batch_actions.setEnabled.assert_called_with(True)
    owner.add_images_button.setEnabled.assert_called_with(True)
    owner.preparation_controls.set_busy.assert_called_with(False)
    owner.cancel_batch_button.hide.assert_called_once_with()
    owner.update_selection.assert_called_once_with()


@pytest.mark.parametrize("outcome", ("worker_failed", "cancelled"))
def test_admitted_preview_failure_or_cancellation_retains_only_fresh_retry_selection(tmp_path, monkeypatch, outcome):
    from qt_app import ingest_page as module

    source=tmp_path / "selected.png"
    owner=Mock()
    owner._batch_completion_context="add_images_preview"
    owner._active_add_images_preview_request=("files",(source,),True)
    owner._pending_add_images_request=None
    owner._shutdown_requested=False
    owner._finish_preparation_editor.return_value=None
    monkeypatch.setattr(module.QMessageBox,"critical",Mock())
    if outcome=="worker_failed":
        module.IngestPage._batch_failed(owner,"synthetic preview failure")
        assert "Retry Add Images Preview" in module.QMessageBox.critical.call_args.args[2]
    else:
        module.IngestPage._ingest_import_preview_complete(owner,{"processed":0})
        module.QMessageBox.critical.assert_not_called()
    assert owner._pending_add_images_request==("files",(source,),True)
    assert owner._active_add_images_preview_request is None
    owner.retry_add_images_button.show.assert_called_once_with()
    assert "Selection retained" in owner.batch_summary.setText.call_args.args[0]
    owner.state.finish_long_operation.assert_called_once_with("ingest")


def test_preparation_native_onnx_failure_names_repair_in_visible_status(monkeypatch):
    from qt_app import ingest_page as module

    owner=Mock()
    owner._batch_completion_context="preparation"
    owner._batch_task=Mock()
    owner._batch_paths=[]
    owner._shutdown_requested=False
    owner._finish_preparation_editor.return_value=None
    monkeypatch.setattr(module,"show_ai_tag_runtime_recovery",Mock())
    module.IngestPage._batch_failed(
        owner,
        "DLL load failed while importing onnxruntime_pybind11_state: "
        "The specified module could not be found.",
    )
    assert "Repair the shared AI Tag runtime" in owner.batch_summary.setText.call_args.args[0]
    args=module.show_ai_tag_runtime_recovery.call_args.args
    assert args[1][0]=="AI Tag Runtime Could Not Load"
    assert "Shared AI Tag runtime" in args[1][1]
    owner.state.finish_long_operation.assert_called_once_with("ingest")


@pytest.mark.parametrize("outcome", ("complete", "failed", "shutdown_complete", "shutdown_failed"))
def test_add_images_late_preview_keeps_selection_without_review(tmp_path, monkeypatch, outcome):
    from core.ingest_import import IngestImportPlan
    from qt_app import ingest_page as module

    source=tmp_path/"selected.png"
    owner=Mock()
    owner._batch_task=module._BatchTask(lambda *_: None, ())
    owner._batch_task.cancel()
    owner._batch_completion_context="add_images_preview"
    owner._active_add_images_preview_request=("files",(source,),True)
    owner._pending_add_images_request=None
    owner._shutdown_requested=outcome.startswith("shutdown")
    owner._finish_preparation_editor.return_value=None
    monkeypatch.setattr(module,"IngestImportPreviewDialog",Mock(
        side_effect=AssertionError("A cancelled or closing preview cannot offer transfer")))
    monkeypatch.setattr(module.QMessageBox,"critical",Mock(
        side_effect=AssertionError("A cancelled or closing preview cannot interrupt shutdown")))

    if outcome.endswith("failed"):
        module.IngestPage._batch_failed(owner,"synthetic late failure")
    else:
        module.IngestPage._ingest_import_preview_complete(owner,IngestImportPlan(tmp_path/"ingest"))

    assert owner._active_add_images_preview_request is None
    owner._notify_background_work_finished.assert_called_once_with()
    if owner._shutdown_requested:
        assert owner._pending_add_images_request is None
    else:
        assert owner._pending_add_images_request == ("files",(source,),True)
        owner.retry_add_images_button.show.assert_called_once_with()
        assert "Retry Add Images Preview" in owner.batch_summary.setText.call_args.args[0]


def test_transfer_failure_does_not_offer_preview_retry(tmp_path, monkeypatch):
    from qt_app import ingest_page as module

    owner=Mock()
    owner._batch_completion_context="add_images_apply"
    owner._active_add_images_preview_request=None
    owner._pending_add_images_request=None
    owner._shutdown_requested=False
    owner._finish_preparation_editor.return_value=None
    monkeypatch.setattr(module.QMessageBox,"critical",Mock())
    module.IngestPage._batch_failed(owner,"synthetic transfer failure")
    assert owner._pending_add_images_request is None
    owner.retry_add_images_button.show.assert_not_called()
    assert owner.batch_summary.setText.call_args.args[0]=="Batch stopped before completion"


def test_shutdown_drops_in_memory_preview_retry_without_user_prompt(tmp_path, monkeypatch):
    from qt_app import ingest_page as module

    owner=Mock()
    owner._batch_completion_context="add_images_preview"
    owner._active_add_images_preview_request=("files",(tmp_path / "selected.png",),False)
    owner._pending_add_images_request=None
    owner._shutdown_requested=True
    owner._finish_preparation_editor.return_value=None
    monkeypatch.setattr(module.QMessageBox,"critical",Mock())
    module.IngestPage._batch_failed(owner,"closing")
    assert owner._active_add_images_preview_request is None
    assert owner._pending_add_images_request is None
    owner.retry_add_images_button.show.assert_not_called()
    module.QMessageBox.critical.assert_not_called()


def test_file_preview_places_families_at_ingest_root_and_compares_copy_move_space(tmp_path):
    planner, _moves = _planner(tmp_path)
    image = _family(tmp_path / "outside" / "nested", "one.png")
    unsupported = tmp_path / "outside" / "notes.pdf"
    unsupported.write_bytes(b"not an image")

    plan = planner.preview_files([image, unsupported])
    assert not plan.errors
    assert plan.unsupported == (unsupported,)
    assert len(plan.items) == 1
    item = plan.items[0]
    assert item.destination == planner.ingest_root
    assert item.copy_plan is not None and item.copy_plan.mode == "copy"
    assert item.move_plan is not None and item.move_plan.mode == "rename"
    assert plan.required_bytes("copy") > 0
    assert plan.required_bytes("move") == 0
    assert item.ready_for("copy") and item.ready_for("move")
    assert "directly" in plan.subfolder_consequence


def test_folder_preview_preserves_subfolders_and_reports_orphan_entries(tmp_path):
    planner, _moves = _planner(tmp_path)
    source = tmp_path / "camera-roll"
    image = _family(source / "trip" / "day-one", "photo.webp")
    orphan = source / "trip" / "readme.md"
    orphan.write_text("not part of an image family", encoding="utf-8")

    plan = planner.preview_folder(source)
    assert plan.preserves_subfolders
    assert plan.items[0].source == image
    assert plan.items[0].destination == planner.ingest_root / "trip" / "day-one"
    assert orphan in plan.unsupported
    assert image.with_suffix(".txt") not in plan.unsupported
    assert "preserved" in plan.subfolder_consequence


def test_preview_reports_exact_duplicates_and_name_collisions_without_renaming(tmp_path):
    planner, _moves = _planner(tmp_path)
    existing = _family(planner.ingest_root, "existing.png", b"same bytes")
    duplicate = _family(tmp_path / "source-one", "duplicate.png", b"same bytes")
    collision = _family(tmp_path / "source-two", "existing.png", b"new bytes!!")

    plan = planner.preview_files([duplicate, collision])
    duplicate_item = next(item for item in plan.items if item.source == duplicate)
    collision_item = next(item for item in plan.items if item.source == collision)
    assert duplicate_item.duplicate_of == existing
    assert not duplicate_item.ready_for("copy")
    assert collision_item.duplicate_of is None
    assert collision_item.copy_plan is not None
    assert any("Destination collision" in error for error in collision_item.copy_plan.errors)
    assert collision_item.move_plan is not None
    assert any("Destination collision" in error for error in collision_item.move_plan.errors)
    assert plan.duplicates == [duplicate_item]


def test_preview_exposes_source_and_destination_roles_and_boundary_confirmation(tmp_path):
    source = tmp_path / "shared-source"
    ingest = tmp_path / "working" / "ingest"
    ingest.mkdir(parents=True)
    source.mkdir()
    source_profile = LibraryProfile.create(
        "Team share", source, LibraryRole.NETWORK_SHARED,
    )
    destination_profile = LibraryProfile.create(
        "Private work", ingest.parent, LibraryRole.LOCAL_ONLY,
    )
    registry = LibraryProfileRegistry((source_profile, destination_profile))
    moves = MoveHistoryService(tmp_path / "user" / "move_history.json")
    planner = IngestImportPlanningService(
        ingest, library_registry=registry, transfers=moves,
    )
    image = _family(source, "shared.jpg")

    plan = planner.preview_files([image])
    assert plan.items[0].source_profile == source_profile
    assert plan.items[0].source_role == "Network / Shared"
    assert plan.destination_profile == destination_profile
    assert plan.destination_role == "Local Only"
    assert plan.boundary_decision is not None
    assert plan.boundary_decision.blocked_by_default
    assert plan.items[0].move_plan is not None
    assert plan.items[0].move_plan.mode=="copy_remove"
    with pytest.raises(PermissionError, match="Local Only"):
        moves.copy(
            image,
            ingest,
            preview=plan.items[0].copy_plan,
            collision_policy="error",
            boundary_decision=plan.boundary_decision,
        )


def test_folder_overlap_and_cancellation_fail_before_writes(tmp_path):
    planner, _moves = _planner(tmp_path)
    image = _family(tmp_path / "source", "one.png")
    overlap = planner.preview_folder(planner.ingest_root.parent)
    assert overlap.errors and not overlap.items

    with pytest.raises(InterruptedError, match="before any files changed"):
        planner.preview_files([image], should_cancel=lambda: True)
    assert image.exists()
    assert not any(planner.ingest_root.iterdir())


def test_add_images_dialog_switches_exact_copy_move_preview_and_gates_boundary(
    monkeypatch, tmp_path, qt_test_scope,
):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    from qt_app.ingest_import_dialog import IngestImportPreviewDialog

    app = qt_test_scope.app
    source = tmp_path / "shared"
    ingest = tmp_path / "private" / "ingest"
    source.mkdir(); ingest.mkdir(parents=True)
    source_profile = LibraryProfile.create(
        "Team share", source, LibraryRole.NETWORK_SHARED,
    )
    destination_profile = LibraryProfile.create(
        "Private work", ingest.parent, LibraryRole.LOCAL_ONLY,
    )
    registry = LibraryProfileRegistry((source_profile, destination_profile))
    moves = MoveHistoryService(tmp_path / "user" / "move_history.json")
    planner = IngestImportPlanningService(
        ingest, library_registry=registry, transfers=moves,
    )
    image = _family(source, "sample.png")
    plan = planner.preview_files([image])
    last_image = _family(source, "last-page.png")
    last_item = planner.preview_files([last_image]).items[0]
    plan.items = plan.items * 250 + [last_item]

    dialog = IngestImportPreviewDialog(plan)
    qt_test_scope.show(dialog)
    try:
        assert dialog.action() == "copy"
        assert dialog.summary.text() == "251 of 251 ready to copy"
        assert "Space needed:" in dialog.capacity.text()
        assert "Available:" in dialog.capacity.text()
        assert str(ingest.parent) in dialog.destination_details.text()
        assert "Local Only" in dialog.destination_details.text()
        assert dialog.tree.topLevelItemCount() == 250
        assert not dialog.exact_paths.isVisible()
        dialog.show_exact_paths.setFocus()
        QTest.keyClick(dialog.show_exact_paths, Qt.Key_Space)
        assert dialog.exact_paths.isVisible()
        copy_text = dialog.exact_paths.toPlainText()
        assert str(image) in copy_text and str(image.with_suffix(".tags.json")) in copy_text
        assert str(ingest / image.name) in copy_text
        assert dialog.next_button.isVisible()
        dialog.next_button.click(); app.processEvents()
        assert dialog.tree.topLevelItemCount() == 1
        assert "251–251 of 251" in dialog.preview_page_label.text()
        assert str(last_image) in dialog.exact_paths.toPlainText()
        assert str(image) not in dialog.exact_paths.toPlainText()
        dialog.previous_button.click(); app.processEvents()
        assert str(image) in dialog.exact_paths.toPlainText()
        assert dialog.boundary_confirmation is not None
        assert not dialog.add_button.isEnabled()
        assert "source-preserving copy" in dialog.tree.topLevelItem(0).text(2)
        assert "Original files stay" in dialog.action_explanation.text()
        assert "open Review Add History" in dialog.action_explanation.text()

        dialog.boundary_confirmation.setChecked(True)
        app.processEvents()
        assert dialog.add_button.isEnabled()
        dialog.action_combo.setCurrentIndex(1)
        app.processEvents()
        assert dialog.action() == "move"
        assert dialog.summary.text() == "251 of 251 ready to move"
        assert "verified copy, then source removal" in dialog.tree.topLevelItem(0).text(2)
        assert "removed only after" in dialog.action_explanation.text()
        assert dialog.add_button.text() == "Move Ready Images to Ingest"
        assert str(image.with_suffix(".tags.json")) in dialog.exact_paths.toPlainText()
        QTest.keyClick(dialog.show_exact_paths, Qt.Key_Space)
        assert not dialog.exact_paths.isVisible()
    finally:
        dialog.close(); app.processEvents()


@pytest.mark.parametrize("action", ["copy", "move"])
def test_ingest_page_apply_uses_exact_preview_and_returns_added_paths(
    tmp_path, action,
):
    from qt_app.ingest_page import IngestPage

    planner, moves = _planner(tmp_path)
    image = _family(tmp_path / f"source-{action}", f"{action}.jpg")
    plan = planner.preview_files([image])
    captured = {}

    def run_batch(operation, label, paths, **kwargs):
        captured["label"] = label
        captured["result"] = operation(
            paths, lambda *_args: None, lambda: False,
        )

    page = SimpleNamespace(
        state=SimpleNamespace(moves=moves),
        _run_batch=run_batch,
    )
    IngestPage._apply_ingest_import(page, plan, action, True)

    result = captured["result"]
    target = planner.ingest_root / image.name
    assert result["processed"] == 1
    assert result["added"] == [str(target)]
    assert "rescan_ingest" not in result
    assert target.exists()
    assert image.exists() is (action == "copy")
    record = moves.last_available()
    assert record is not None and record.operation_kind == action
    assert result["organization_group_id"] == record.group_id
    assert record.group_id.startswith("ingest-add-")
    assert result["organization_operation_ids"] == (record.operation_id,)
    assert result["organization_members"] == ({"operation_id":record.operation_id,
        "from":str(image),"to":str(target)},)
    assert record.reason == (
        "Add Images: Copy to Ingest"
        if action == "copy" else "Add Images: Move to Ingest"
    )


@pytest.mark.parametrize("has_library", [False, True])
def test_ingest_completion_places_added_target_in_preparation_gallery_without_rescan(
    tmp_path, has_library,
):
    from qt_app.ingest_page import IngestPage

    target = tmp_path / "ingest" / "added.png"
    target.parent.mkdir(); target.write_bytes(b"synthetic")
    page = SimpleNamespace(
        _batch_completion_context="add_images_apply",
        state=SimpleNamespace(finish_long_operation=Mock()),
        _batch_task=object(),
        batch_actions=Mock(),
        refresh_button=Mock(),
        batch_progress=Mock(),
        cancel_batch_button=Mock(),
        _state_cache={"stale":"value"},
        _shutdown_requested=False,
        _set_move_undo_available=Mock(),
        images=[],
        settings=SimpleNamespace(library_registry=lambda: SimpleNamespace(profiles=("fixture",) if has_library else ())),
        library_changed=SimpleNamespace(emit=Mock()),
        render_page=Mock(),
        _start_state_scan=Mock(),
        current_path=None,
        selected_paths=Mock(return_value=[]),
        batch_summary=Mock(),
        review_added_button=Mock(),
        _finish_preparation_editor=Mock(return_value=None),
        _notify_background_work_finished=Mock(),
    )
    result = {
        "processed":1,
        "skipped":0,
        "errors":[],
        "added":[str(target)],
        "organization_group_id":"exact-add",
        "organization_operation_ids":("added-id",),
        "organization_paths":(str(target),),
        "summary_lines":["Copied one image family into Ingest."],
    }

    with patch("qt_app.ingest_page.QMessageBox.warning") as warning:
        IngestPage._batch_complete(page, result)

    warning.assert_not_called()
    assert page.images == [target]
    assert page._organization_scope.operation_ids == ("added-id",)
    assert page._move_undo_context
    if has_library:
        page.library_changed.emit.assert_called_once_with()
    else:
        page.library_changed.emit.assert_not_called()
    page.render_page.assert_called_once_with()
    page._start_state_scan.assert_called_once_with([target])
    assert page._recent_ingest_paths == (target,)
    page.review_added_button.setVisible.assert_called_with(True)


@pytest.mark.parametrize("action", ["copy", "move"])
@pytest.mark.parametrize("stop", ["cancel", "recovery"])
def test_add_batch_retains_exact_completed_members_and_stops_before_later_work(tmp_path,action,stop):
    from qt_app.ingest_page import IngestPage
    from core.verified_transfer import TransferRecoveryRequired

    planner,moves=_planner(tmp_path)
    images=[_family(tmp_path/"source",f"{index}.png",str(index).encode()) for index in range(3)]
    plan=planner.preview_files(images)
    original=getattr(moves,action);calls=[];completed=[]
    def transfer(image,destination,**kwargs):
        calls.append((image,kwargs["group_id"]))
        if len(calls)==2:
            if stop=="cancel":raise InterruptedError("synthetic cancellation")
            error=TransferRecoveryRequired("synthetic uncertain transfer")
            error.operation_id="pending-transfer"
            raise error
        result=original(image,destination,**kwargs);completed.append(result);return result
    setattr(moves,action,transfer)
    captured=[]
    owner=SimpleNamespace(state=SimpleNamespace(moves=moves),
        _run_batch=lambda operation,label,paths,**kwargs:captured.append(operation(paths,lambda *a:None,lambda:False)))
    IngestPage._apply_ingest_import(owner,plan,action,True)
    result=captured[0]
    assert len(calls)==2 and len({group for _,group in calls})==1
    assert result["processed"]==1 and result["added"]==[completed[0].files[0]["to"]]
    assert result["organization_operation_ids"]==(completed[0].operation_id,)
    assert result["organization_group_id"]==calls[0][1]
    assert result["cancelled"] is (stop=="cancel")
    assert result["recovery_required"] is (stop=="recovery")
    assert result["recovery_operation_id"]==("pending-transfer" if stop=="recovery" else "")
    assert result["recovery_not_attempted"]==(1 if stop=="recovery" else 0)
    if stop=="cancel":
        assert result["summary_lines"][0] == "Add Images stopped. Check for an interrupted image before retrying."
        assert "fresh preview" in "\n".join(result["summary_lines"])
        assert "Paused safely after the current image" not in result["summary_lines"][0]
    assert images[2].exists() and not (planner.ingest_root/images[2].name).exists()


def test_review_added_images_preserves_filters_selection_and_exact_queue():
    from qt_app.ingest_page import IngestPage

    added=(Path("synthetic/new-one.png"),Path("synthetic/new-two.png"))
    old=Path("synthetic/previous.png")
    page=SimpleNamespace(_batch_task=None,_recent_ingest_paths=added,
        images=[old,*added],selected={old},search="old-filter",stage="complete",
        review_selected_data=Mock())
    IngestPage.review_added_images(page)
    page.review_selected_data.assert_called_once_with(paths=added)
    assert page.selected=={old} and page.search=="old-filter" and page.stage=="complete"


def test_single_recent_import_hides_batch_shortcut_only_with_exact_inspector_action():
    from qt_app.ingest_page import IngestPage

    imported=Path("synthetic/new-one.png")
    other=Path("synthetic/previous.png")
    button=Mock()
    page=SimpleNamespace(
        review_added_button=button,_recent_ingest_paths=(imported,),
        current_path=imported,current_record=object(),current_report=object(),
        _summary_visible=True,_ingest_narrow_layout=False,
        _narrow_inspector_open=False,
    )
    IngestPage._sync_review_added_button(page)
    button.setVisible.assert_called_with(False)

    page._summary_visible=False
    IngestPage._sync_review_added_button(page)
    button.setVisible.assert_called_with(True)

    page._summary_visible=True
    page._ingest_narrow_layout=True
    IngestPage._sync_review_added_button(page)
    button.setVisible.assert_called_with(True)
    page._narrow_inspector_open=True
    IngestPage._sync_review_added_button(page)
    button.setVisible.assert_called_with(False)

    page.current_path=other
    IngestPage._sync_review_added_button(page)
    button.setVisible.assert_called_with(True)
    page.current_path=imported
    page._recent_ingest_paths=(imported,other)
    IngestPage._sync_review_added_button(page)
    button.setVisible.assert_called_with(True)


def test_review_added_images_does_not_silently_review_partial_or_busy_scope():
    from qt_app.ingest_page import IngestPage

    one,two=Path("synthetic/one.png"),Path("synthetic/two.png")
    page=SimpleNamespace(_batch_task=None,_recent_ingest_paths=(one,two),
        images=[one],review_selected_data=Mock())
    with patch("qt_app.ingest_page.QMessageBox.information") as message:
        IngestPage.review_added_images(page)
    message.assert_called_once()
    page.review_selected_data.assert_not_called()
    page._batch_task=object()
    with patch("qt_app.ingest_page.show_operation_in_progress") as busy:
        IngestPage.review_added_images(page)
    busy.assert_called_once()
    page.review_selected_data.assert_not_called()
