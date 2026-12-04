from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest


@pytest.mark.parametrize("index",[1,2])
def test_clear_and_remove_filters_preserve_stage_and_selection(monkeypatch,qt_test_scope,index):
    monkeypatch.setenv("TAG_MANAGER_UI_TEST","1")
    from qt_app.main_window import TagManagerWindow
    window=qt_test_scope.show(TagManagerWindow())
    window.navigation.setCurrentRow(index)
    qt_test_scope.settle()
    page=window.stack.currentWidget()
    page.stage_tabs.setCurrentIndex(1)
    selection={"synthetic-selected.png"}
    attr="selected" if index==1 else "batch_selected"
    setattr(page,attr,selection.copy())
    page.search.setText("example")
    page.state_filter.setCurrentIndex(1)
    page.resolution_filter.combo.setCurrentIndex(1)
    page.filter_panel._chips["Resolution"].click()
    assert page.resolution_filter.selected_state()==""
    assert page.search.text()=="example"
    assert page.state_filter.currentData()!="all"
    page.resolution_filter.combo.setCurrentIndex(1)
    render=Mock()
    monkeypatch.setattr(page,"render_page" if index==1 else "apply_filters",render)
    page.filter_panel.clear_button.click()
    assert page.search.text()==""
    assert page.state_filter.currentData()=="all"
    assert page.resolution_filter.selected_state()==""
    assert page.current_stage()=="partial"
    assert getattr(page,attr)==selection
    assert not page.filter_panel._chips
    render.assert_called_once()
    assert not (page._filter_search_timer if index==1 else page._search_timer).isActive()


def test_hidden_stage_filter_has_no_stale_chip(monkeypatch,qt_test_scope):
    monkeypatch.setenv("TAG_MANAGER_UI_TEST","1")
    from qt_app.main_window import TagManagerWindow
    window=qt_test_scope.show(TagManagerWindow())
    window.navigation.setCurrentRow(2)
    qt_test_scope.settle()
    page=window.dataset_page
    page.projection_filter.setCurrentIndex(1)
    assert "Training TXT" in page.filter_panel._chips
    page.stage_tabs.setCurrentIndex(1)
    assert page.projection_filter.currentData()=="all"
    assert "Training TXT" not in page.filter_panel._chips
    page.state_filter.setCurrentIndex(1)
    assert "Image Knowledge" in page.filter_panel._chips
    page.stage_tabs.setCurrentIndex(0)
    assert page.state_filter.currentData()=="all"
    assert "Image Knowledge" not in page.filter_panel._chips


def test_ingest_filename_search_intersects_resolution_without_file_reads():
    from qt_app.ingest_page import IngestPage
    selected=Path("missing/EXAMPLE.png")
    other=Path("missing/other.png")
    filter_paths=Mock(side_effect=lambda paths:[p for p in paths if p==selected])
    owner=SimpleNamespace(search=SimpleNamespace(text=lambda:" example "),resolution_filter=SimpleNamespace(filter_paths=filter_paths))
    assert IngestPage._resolution_filtered_paths(owner,[selected,other])==[selected]
    filter_paths.assert_called_once_with([selected])
