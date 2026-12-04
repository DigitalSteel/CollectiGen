"""Synthetic receipt-backed Add Images execution, pause and restart checks."""
from __future__ import annotations

import os
from pathlib import Path
from types import SimpleNamespace

from PIL import Image
import pytest

from core.edit_service import MoveHistoryService
from core.ingest_add_execution import AddImagesBatchExecutor
from core.ingest_import import IngestImportPlanningService


def _image(path: Path, color: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (8, 8), color).save(path)
    path.with_suffix(".txt").write_text("synthetic", encoding="utf-8")
    return path


def _services(tmp_path: Path):
    ingest = tmp_path / "ingest"
    ingest.mkdir(exist_ok=True)
    moves = MoveHistoryService(tmp_path / "history" / "moves.json", recover=False)
    planner = IngestImportPlanningService(ingest, transfers=moves)
    return ingest, moves, planner, AddImagesBatchExecutor(moves)


@pytest.mark.parametrize("action", ["copy", "move"])
def test_ordinary_add_pauses_between_families_and_continues_after_restart(tmp_path, action):
    ingest, moves, planner, executor = _services(tmp_path)
    first = _image(tmp_path / "source" / "first.png", "red")
    second = _image(tmp_path / "source" / "second.png", "blue")
    plan = planner.preview_files([first, second])
    paused = [False]
    def progress(_index, _total, _name):
        paused[0] = True
    result = executor.run_initial(plan, action, origin="ordinary_files",
        boundary_confirmed=True, progress=progress, should_pause=lambda: paused[0])
    assert (result.status, result.completed, result.remaining, result.held) == (
        "paused", 1, 1, 0)
    assert len(result.records) == 1 and (ingest / first.name).exists()
    assert second.exists() and not (ingest / second.name).exists()

    _ingest, restarted_moves, fresh_planner, restarted = _services(tmp_path)
    saved = restarted.store.read(result.parent_id)
    assert saved.group_id == result.group_id and saved.action == action
    fresh = fresh_planner.preview_exact_selection(
        [second], source_root=None, preserves_subfolders=False,
    )
    resumed = restarted.run_remaining(result.parent_id, fresh,
        boundary_confirmed=True, progress=lambda *_: None, should_pause=lambda: False)
    assert (resumed.status, resumed.completed, resumed.remaining, resumed.held) == (
        "complete", 2, 0, 0)
    assert len(resumed.records) == 1 and restarted.store.active() == ()
    assert (ingest / second.name).exists()
    assert first.exists() is (action == "copy")
    assert second.exists() is (action == "copy")


def test_protected_origin_never_creates_saved_add_batch(tmp_path):
    _ingest, _moves, planner, executor = _services(tmp_path)
    source = _image(tmp_path / "source" / "result.png", "green")
    plan = planner.preview_files([source])
    with pytest.raises(ValueError, match="Protected result handoffs"):
        executor.run_initial(plan, "copy", origin="protected_result",
            boundary_confirmed=True, progress=lambda *_: None,
            should_pause=lambda: False)
    assert executor.store.active() == ()


def test_pause_before_sealing_keeps_sources_and_creates_no_parent(tmp_path):
    ingest, _moves, planner, executor = _services(tmp_path)
    source = _image(tmp_path / "source" / "unstarted.png", "purple")
    plan = planner.preview_files([source])
    with pytest.raises(InterruptedError, match="before changing files"):
        executor.run_initial(plan, "copy", origin="ordinary_files",
            boundary_confirmed=True, progress=lambda *_: None,
            should_pause=lambda: True)
    assert executor.store.active() == ()
    assert source.exists() and not (ingest / source.name).exists()


def test_initial_batch_seals_only_ready_families_when_preview_skips_duplicate(tmp_path):
    ingest, _moves, planner, executor = _services(tmp_path)
    duplicate = _image(tmp_path / "source" / "same.png", "red")
    existing = ingest / duplicate.name
    existing.write_bytes(duplicate.read_bytes())
    unique = _image(tmp_path / "source" / "unique.png", "blue")
    plan = planner.preview_files([duplicate, unique])
    assert len(plan.duplicates) == 1 and [item.source for item in plan.ready("copy")] == [unique]
    result = executor.run_initial(plan, "copy", origin="ordinary_files",
        boundary_confirmed=True, progress=lambda *_: None,
        should_pause=lambda: False)
    assert result.status == "complete" and result.completed == 1
    assert existing.read_bytes() == duplicate.read_bytes()
    assert (ingest / unique.name).exists()


def test_linked_history_source_cannot_enter_ordinary_saved_batch(tmp_path, monkeypatch):
    _ingest, moves, planner, executor = _services(tmp_path)
    source = _image(tmp_path / "source" / "linked.png", "green")
    plan = planner.preview_files([source])
    moves.history_coordinator = object()
    monkeypatch.setattr(moves, "record_for_path", lambda _path: SimpleNamespace(
        recycle_link="linked-recycle", recycle_lifecycle=""))
    with pytest.raises(ValueError, match="linked-history image"):
        executor.run_initial(plan, "copy", origin="ordinary_files",
            boundary_confirmed=True, progress=lambda *_: None,
            should_pause=lambda: False)
    assert executor.store.active() == ()


def test_mutation_after_review_is_held_before_destination_write(tmp_path, monkeypatch):
    ingest, moves, planner, executor = _services(tmp_path)
    source = _image(tmp_path / "source" / "image.png", "purple")
    plan = planner.preview_files([source])
    original_copy = moves.copy
    def change_after_review(image, destination, **kwargs):
        before = source.stat()
        raw = source.read_bytes()
        source.write_bytes(raw[:-1] + bytes([raw[-1] ^ 1]))
        os.utime(source, ns=(before.st_atime_ns, before.st_mtime_ns))
        return original_copy(image, destination, **kwargs)
    monkeypatch.setattr(moves, "copy", change_after_review)
    result = executor.run_initial(plan, "copy", origin="ordinary_files",
        boundary_confirmed=True, progress=lambda *_: None, should_pause=lambda: False)
    assert result.status == "held" and result.held == 1
    assert not result.records and not (ingest / source.name).exists()


def test_failed_transfer_before_child_receipt_stays_held(tmp_path, monkeypatch):
    ingest, moves, planner, executor = _services(tmp_path)
    source = _image(tmp_path / "source" / "image.png", "orange")
    plan = planner.preview_files([source])
    monkeypatch.setattr(moves, "copy", lambda *_a, **_k: (_ for _ in ()).throw(
        RuntimeError("synthetic pre-child failure")))
    result = executor.run_initial(plan, "copy", origin="ordinary_files",
        boundary_confirmed=True, progress=lambda *_: None, should_pause=lambda: False)
    assert result.status == "held" and result.held == 1
    assert result.recovery_operation_id == ""
    assert executor.store.active() == (result.parent_id,)
    assert source.exists() and not (ingest / source.name).exists()
