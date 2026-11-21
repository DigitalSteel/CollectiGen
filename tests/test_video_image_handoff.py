"""A card's video handoff preserves the clicked image and existing page guards."""
from pathlib import Path
from types import SimpleNamespace

import pytest

from qt_app.gallery import ImageCard, ImageCardGrid
from qt_app.ingest_page import IngestPage
from qt_app.dataset_page import DatasetPage
from qt_app import video_generation_workflow


def test_unconfigured_gallery_card_does_not_advertise_unhandled_generation_actions(
    qt_test_scope, monkeypatch, tmp_path,
):
    card = ImageCard(tmp_path / "context-only.png")
    emitted = []
    card.file_action_requested.connect(lambda *values: emitted.append(values))
    qt_test_scope.show(card)
    menu, actions = card._build_context_menu()
    try:
        assert actions["remix"] is None and actions["animate"] is None
        labels = [action.text() for action in menu.actions()]
        assert "Remix This Image…" not in labels
        assert "Animate This Image…" not in labels
        monkeypatch.setattr(card, "_build_context_menu", lambda: (menu, actions))
        monkeypatch.setattr(menu, "exec", lambda *_: None)
        card._show_context_menu(card.mapToGlobal(card.rect().center()))
        assert not emitted
    finally:
        menu.close()
        card.close()


def test_animate_context_action_uses_clicked_image_even_with_multi_selection(
    qt_test_scope, monkeypatch, tmp_path,
):
    clicked = tmp_path / "clicked.png"
    other = tmp_path / "other.png"
    card = ImageCard(clicked)
    card.set_generation_actions(True)
    card.selection_enabled = True
    card.set_marked_selected(True)
    card.gallery_selection_count = 2
    grid = ImageCardGrid()
    grid._all_selected = {str(clicked), str(other)}
    card.file_action_requested.connect(grid._file_action)
    emitted = []
    grid.file_action_requested.connect(lambda paths, action: emitted.append((paths, action)))
    qt_test_scope.show(card)
    menu, actions = card._build_context_menu()
    try:
        animate = actions["animate"]
        assert animate.text() == "Animate This Image…"
        assert "original image stays unchanged" in animate.toolTip()
        assert animate.isEnabled()
        assert menu.actions().index(animate) == menu.actions().index(actions["remix"]) + 1
        monkeypatch.setattr(card, "_build_context_menu", lambda: (menu, actions))
        monkeypatch.setattr(menu, "exec", lambda *_: animate)
        card._show_context_menu(card.mapToGlobal(card.rect().center()))
        assert emitted == [([clicked], "animate_this_image")]
    finally:
        menu.close()
        card.close()
        grid.close()


def test_animate_action_requires_readable_source(qt_test_scope, tmp_path):
    card = ImageCard(tmp_path / "unavailable.png")
    card.set_generation_actions(True)
    card.set_storage_availability(SimpleNamespace(readable=False, ready_for_write=False,
                                                   label="Unavailable"))
    qt_test_scope.show(card)
    menu, actions = card._build_context_menu()
    try:
        assert not actions["animate"].isEnabled()
        assert not actions["remix"].isEnabled()
    finally:
        menu.close()
        card.close()


@pytest.mark.parametrize("page_type", [IngestPage, DatasetPage])
def test_image_page_dispatches_exact_single_video_source_and_respects_busy_gate(
    page_type, monkeypatch, tmp_path,
):
    clicked = tmp_path / "clicked.png"
    other = tmp_path / "other.png"
    calls = []
    monkeypatch.setattr(video_generation_workflow, "open_video_generation_workspace",
                        lambda parent, *, source_path: calls.append((parent, source_path)))
    page = SimpleNamespace(_batch_task=None, batch_mode=False)
    page_type._gallery_file_action(page, (clicked, other), "animate_this_image")
    assert calls == [(page, clicked)]
    page_type._gallery_file_action(page, (), "animate_this_image")
    assert calls == [(page, clicked)]
    page._batch_task = object()
    if page_type is DatasetPage:
        from qt_app import dataset_page
        monkeypatch.setattr(dataset_page, "show_operation_in_progress", lambda *_: None)
    page_type._gallery_file_action(page, (clicked,), "animate_this_image")
    assert calls == [(page, clicked)]
