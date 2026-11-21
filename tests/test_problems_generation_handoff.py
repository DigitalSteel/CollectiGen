"""Synthetic Problems-to-Generate repair handoff preserves the original."""
from __future__ import annotations

from types import SimpleNamespace

from test_problems_responsiveness import _dialog


def _show_images(dialog, paths):
    dialog.images = list(paths)
    dialog.render_page()


def test_visible_repair_button_keeps_original_and_records_historical_context(monkeypatch, tmp_path):
    from qt_app import generation_workflow

    app, dialog, moves = _dialog(monkeypatch, tmp_path)
    problems = tmp_path / "Problems"
    problems.mkdir()
    path = problems / "repair.png"
    original_bytes = b"synthetic original stays in Problems"
    path.write_bytes(original_bytes)
    dialog.settings.problems_directory = str(problems)
    moves.record_for_path = lambda _path: SimpleNamespace(
        reason="saved move reason, not a diagnosis",
        files=[{"from": str(tmp_path / "former" / path.name), "to": str(path)}],
    )
    calls = []
    monkeypatch.setattr(generation_workflow, "open_generation_workspace",
                        lambda *args, **kwargs: calls.append((args, kwargs)))
    try:
        _show_images(dialog, (path,))
        dialog.select_path(str(path))
        assert dialog.repair_button.isVisible() and dialog.repair_button.isEnabled()
        assert "Recorded move reason" in dialog.details.text()
        dialog.repair_button.click()
        assert len(calls) == 1
        assert calls[0][0] == (dialog,)
        assert calls[0][1] == {
            "paths": (path,), "remix": True,
            "repair_context": {
                "reason": "saved move reason, not a diagnosis",
                "original_location": str(tmp_path / "former" / path.name),
                "source_workspace": "Problems",
            },
        }
        assert path.read_bytes() == original_bytes
        assert dialog.current_path == path
    finally:
        dialog.close(); app.processEvents()


def test_gallery_remix_and_animate_use_clicked_image_not_prior_selection(monkeypatch, tmp_path):
    from qt_app import generation_workflow, video_generation_workflow

    app, dialog, _moves = _dialog(monkeypatch, tmp_path)
    problems = tmp_path / "Problems"
    problems.mkdir()
    first, second = problems / "first.png", problems / "second.png"
    first.write_bytes(b"first original")
    second.write_bytes(b"second original")
    dialog.settings.problems_directory = str(problems)
    image_calls, video_calls = [], []
    monkeypatch.setattr(generation_workflow, "open_generation_workspace",
                        lambda *args, **kwargs: image_calls.append((args, kwargs)))
    monkeypatch.setattr(video_generation_workflow, "open_video_generation_workspace",
                        lambda *args, **kwargs: video_calls.append((args, kwargs)))
    try:
        _show_images(dialog, (first, second))
        dialog.select_path(str(first))
        dialog.gallery._file_action(str(second), "remix", "this")
        assert image_calls[0][1]["paths"] == (second,)
        assert dialog.current_path == second
        dialog.select_path(str(first))
        dialog.gallery._file_action(str(second), "animate_this_image", "this")
        assert video_calls == [((dialog,), {"source_path": second})]
        assert dialog.current_path == second
        assert first.read_bytes() == b"first original"
        assert second.read_bytes() == b"second original"
    finally:
        dialog.close(); app.processEvents()


def test_repair_dispatch_blocks_scan_operation_close_and_unavailable_source(monkeypatch, tmp_path):
    from qt_app import generation_workflow
    from qt_app import problems_dialog as module

    app, dialog, _moves = _dialog(monkeypatch, tmp_path)
    problems = tmp_path / "Problems"
    problems.mkdir()
    path = problems / "repair.png"
    path.write_bytes(b"synthetic")
    dialog.settings.problems_directory = str(problems)
    calls = []
    monkeypatch.setattr(generation_workflow, "open_generation_workspace",
                        lambda *args, **kwargs: calls.append((args, kwargs)))
    notices = []
    monkeypatch.setattr(module.QMessageBox, "information",
                        lambda *_args: notices.append(_args))
    try:
        _show_images(dialog, (path,))
        dialog.select_path(str(path))
        dialog._scan_task = object()
        dialog.repair_current()
        dialog._scan_task = None
        dialog._operation_task = object()
        dialog.repair_current()
        dialog._operation_task = None
        dialog._close_after_operation = True
        dialog.repair_current()
        dialog._close_after_operation = False
        path.unlink()
        dialog.repair_current()
        assert not calls
        assert notices and "Restore local access" in notices[-1][-1]
    finally:
        dialog._scan_task = None
        dialog._operation_task = None
        dialog._close_after_operation = False
        dialog.close(); app.processEvents()
