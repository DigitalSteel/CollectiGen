from types import SimpleNamespace
from pathlib import Path

from PIL import Image

from qt_app.media_library_dialog import MediaLibraryDialog
from test_video_ingest_ui import _until


def _state():
    return SimpleNamespace(begin_long_operation=lambda *a, **k: (True, None),
                           finish_long_operation=lambda *a: None)


def _registered_video(root):
    """A typed header fixture; it proves record routing, not decoder output."""
    from dataclasses import replace
    from hashlib import sha256
    from core.video_asset import VideoAssetRecord
    from core.video_generation import VideoSourceAsset
    from test_video_ingest import _fixture

    root.mkdir(parents=True, exist_ok=True)
    _service, _receipt, source, _ingest, _history, descriptor = _fixture(root)
    raw = b"\x00\x00\x00\x18ftypisom" + b"\x00" * 20
    source.write_bytes(raw)
    digest = sha256(raw).hexdigest()
    descriptor.update(sha256=digest, byte_length=len(raw))
    descriptor["source_asset"] = replace(VideoSourceAsset.from_dict(descriptor["source_asset"]),
        sha256=digest, byte_length=len(raw)).to_dict()
    descriptor["generation"]["request"].update(positive_prompt="A synthetic square crosses the frame",
        motion="Steady motion right", camera="Fixed camera", goal="Inspect exact temporal lineage")
    VideoAssetRecord.from_descriptor(descriptor).write_new(source)
    return source


def test_filters_selection_and_library_switch(qt_test_scope, tmp_path):
    one, two = tmp_path / "one", tmp_path / "two"
    one.mkdir(); two.mkdir()
    Image.new("RGB", (4, 4)).save(one / "image.png")
    (one / "video.mp4").write_bytes(b"\x00\x00\x00\x18ftypisom" + b"0" * 20)
    dialog = MediaLibraryDialog(_state(), [("One", one), ("Two", two)])
    qt_test_scope.show(dialog)
    _until(qt_test_scope, lambda: dialog._inventory is not None and dialog._task is None)
    assert dialog.rows.count() == 2
    assert "1 images" in dialog.inventory_summary.text() and "1 videos" in dialog.inventory_summary.text()
    dialog.filter_combo.setCurrentText("Videos")
    assert dialog.rows.count() == 1
    dialog.rows.setCurrentRow(0)
    assert "Unregistered" in dialog.details.toPlainText()
    assert not dialog.play_button.isEnabled()
    assert not dialog.copy_button.isVisible()
    dialog.filter_combo.setCurrentText("Images")
    dialog.rows.setCurrentRow(0)
    assert dialog.rows.count() == 1 and not dialog.play_button.isEnabled()
    dialog.library_combo.setCurrentIndex(1)
    _until(qt_test_scope, lambda: dialog._inventory is not None and dialog._task is None)
    assert dialog.rows.count() == 0
    assert "No media matches" in dialog.details.toPlainText()
    dialog.close()


def test_media_review_paging_never_selects_hidden_rows(qt_test_scope, tmp_path, monkeypatch):
    from core.media_inventory import MediaEntry, MediaInventory
    import qt_app.media_library_dialog as module
    rows = tuple(MediaEntry(tmp_path / f"{n}.png", "Image", "Still image", "image", True) for n in range(101))
    monkeypatch.setattr(module, "scan_media", lambda *a, **k: MediaInventory(rows, True))
    dialog = MediaLibraryDialog(_state(), [("Synthetic", tmp_path)])
    qt_test_scope.show(dialog)
    _until(qt_test_scope, lambda: dialog._inventory is not None and dialog._task is None)
    assert dialog.rows.count() == 100
    dialog.next_button.click()
    assert dialog.rows.count() == 1
    assert dialog._selected_path is None and not dialog.play_button.isEnabled()
    dialog.close()


def test_nested_registered_video_routes_exact_record_and_stale_bytes_fail_player(qt_test_scope, tmp_path):
    source = _registered_video(tmp_path / "nested")
    dialog = MediaLibraryDialog(_state(), [("Synthetic", tmp_path)])
    qt_test_scope.show(dialog)
    _until(qt_test_scope, lambda: dialog._inventory is not None and dialog._task is None)
    assert dialog.rows.count() == 1
    dialog.rows.setCurrentRow(0)
    _until(qt_test_scope, lambda: dialog._record is not None and dialog._task is None)
    assert dialog._selected_path == source
    assert "A synthetic square" in dialog.details.toPlainText()
    assert dialog.play_button.isEnabled()
    # Header-compatible tampering after selection must not show even one frame.
    source.write_bytes(source.read_bytes()[:-1] + b"x")
    dialog.play_button.click()
    _until(qt_test_scope, lambda: dialog._player is not None and
           "changed after verification" in dialog._player.status.text())
    assert dialog._player.path == source and dialog._player.allowed_root == tmp_path
    assert dialog._player._shown_pts is None
    dialog.close()
    _until(qt_test_scope, lambda: not dialog.has_active_background_work())


def test_media_review_close_cancels_and_drains_inventory(qt_test_scope, tmp_path, monkeypatch):
    from threading import Event
    from time import sleep
    from unittest.mock import Mock
    import qt_app.media_library_dialog as module

    entered = Event()
    def blocked(root, *, should_cancel):
        entered.set()
        while not should_cancel():
            sleep(.005)
        raise InterruptedError("cancelled safely")
    monkeypatch.setattr(module, "scan_media", blocked)
    state = _state(); state.finish_long_operation = Mock()
    dialog = MediaLibraryDialog(state, [("Synthetic", tmp_path)])
    qt_test_scope.show(dialog)
    _until(qt_test_scope, entered.is_set)
    assert dialog.cancel_button.isVisible()
    finished = []
    dialog.finished.connect(finished.append)
    dialog.close()
    _until(qt_test_scope, lambda: bool(finished))
    assert not dialog.has_active_background_work() and dialog._inventory is None
    state.finish_long_operation.assert_called_once_with("ingest")


def test_subfolder_scope_accepts_nested_library_and_rejects_outside(qt_test_scope, tmp_path, monkeypatch):
    import qt_app.media_library_dialog as module

    library = tmp_path / "library"; library.mkdir()
    nested = library / "nested"; nested.mkdir()
    Image.new("RGB", (4, 4)).save(nested / "one.png")
    outside = tmp_path / "outside"; outside.mkdir()
    dialog = MediaLibraryDialog(_state(), [("Synthetic", library)])
    qt_test_scope.show(dialog)
    _until(qt_test_scope, lambda: dialog._inventory is not None and dialog._task is None)
    monkeypatch.setattr(module.QFileDialog, "getExistingDirectory", lambda *a: str(outside))
    dialog.subfolder_button.click()
    assert dialog.root == library and dialog.library_combo.count() == 1
    assert "inside" in dialog.status.text()
    monkeypatch.setattr(module.QFileDialog, "getExistingDirectory", lambda *a: str(nested))
    dialog.subfolder_button.click()
    _until(qt_test_scope, lambda: dialog._inventory is not None and dialog._task is None)
    assert dialog.root == nested and dialog.rows.count() == 1
    assert dialog._inventory.rows[0].path == nested / "one.png"
    dialog.close()
