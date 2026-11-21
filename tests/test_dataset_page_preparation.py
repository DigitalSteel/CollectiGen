"""Cold Dataset handoff preserves authority while avoiding GUI recomputation."""
from types import SimpleNamespace
from unittest.mock import Mock
from pathlib import Path

import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QImage
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from core import AppSettings,AppState,TagDatabase
from qt_app import dataset_page as module


@pytest.fixture
def prepared_inputs(tmp_path,monkeypatch):
    user=tmp_path/"user"; user.mkdir()
    defaults=tmp_path/"defaults"; defaults.mkdir()
    monkeypatch.setattr(module,"USER_DATA_DIR",user)
    monkeypatch.setattr(module,"DEFAULTS_DIR",defaults)
    monkeypatch.setattr(module,"CATEGORIES_PATH",user/"categories.json")
    state=AppState(settings=AppSettings(),knowledge=TagDatabase(user/"tags.json"))
    characters=SimpleNamespace()
    categories=SimpleNamespace()
    service=SimpleNamespace(context_fingerprint=Mock(return_value="prepared-context"))
    monkeypatch.setattr(module,"CharacterDatabase",Mock(return_value=characters))
    monkeypatch.setattr(module,"CategoryRegistry",Mock(return_value=categories))
    monkeypatch.setattr(module,"ImageWorkflowStateService",Mock(return_value=service))
    return state,user,defaults,service


@pytest.mark.parametrize("change",[
    "knowledge","loaded_bytes","relationships_revision","policy",
    "characters.json","series.json","outfits.json","relationships.json",
    "categories.json","automation_rules.json","default_rules","default_relationships",
    "default_conflicts","in_memory_rule",
])
def test_preparation_rejects_changed_authority(prepared_inputs,change):
    state,user,defaults,service=prepared_inputs
    preparation=module.prepare_dataset_page(state)
    assert preparation.is_current(state)
    if change=="knowledge":
        state.knowledge=TagDatabase(user/"replacement.json")
    elif change=="loaded_bytes":
        state.knowledge._loaded_bytes=b'{"tags":[]}'
    elif change=="relationships_revision":
        state.knowledge._relationship_signature_revision+=1
    elif change=="policy":
        state.settings.ignored_plain_language_sentences=["Synthetic ignored sentence"]
    elif change=="in_memory_rule":
        state.knowledge.merge_rules["synthetic"]=SimpleNamespace(
            id="synthetic",source_tags=["one"],target_tag="two",enabled=True,
            require_review=True,extras={},
        )
    else:
        path={"default_rules":defaults/"automation_rules.json",
              "default_relationships":defaults/"relationships.json",
              "default_conflicts":defaults/"conflicts.json"}.get(change,user/change)
        path.write_text("{}",encoding="utf-8")
    assert not preparation.is_current(state)
    service.context_fingerprint.assert_called_once()
    assert callable(service.context_fingerprint.call_args.kwargs["checkpoint"])


def test_preparation_rejects_change_during_work(prepared_inputs):
    state,_,_,service=prepared_inputs
    def changed_context(**_kwargs):
        state.settings.ignored_plain_language_sentences.append("Changed during preparation")
        return "obsolete-context"
    service.context_fingerprint.side_effect=changed_context
    with pytest.raises(RuntimeError,match="changed"):
        module.prepare_dataset_page(state)
    assert service.context_fingerprint.call_count==2


def test_preparation_cancellation_stops_before_loading(prepared_inputs):
    state,*_=prepared_inputs
    job=SimpleNamespace(checkpoint=Mock(return_value=False),update=Mock())
    with pytest.raises(InterruptedError,match="cancelled"):
        module.prepare_dataset_page(state,job)
    module.CharacterDatabase.assert_not_called()


def test_prepared_page_adopts_services_and_consumes_context_once(tmp_path,monkeypatch):
    app=QApplication.instance() or QApplication([])
    state=AppState(settings=AppSettings(),knowledge=TagDatabase(tmp_path/"tags.json"))
    preparation=module.prepare_dataset_page(state)
    context=Mock(wraps=preparation.workflow_states.context_fingerprint)
    monkeypatch.setattr(preparation.workflow_states,"context_fingerprint",context)
    monkeypatch.setattr(module,"CharacterDatabase",Mock(side_effect=AssertionError("reloaded")))
    monkeypatch.setattr(module,"CategoryRegistry",Mock(side_effect=AssertionError("reloaded")))
    page=module.DatasetPage(state,defer_expensive_initialization=True,preparation=preparation)
    try:
        assert page.characters is preparation.characters
        assert page.categories is preparation.categories
        assert page.workflow_states is preparation.workflow_states
        page.set_dataset(None)
        context.assert_not_called()
        page.set_dataset(None)
        context.assert_called_once_with()
    finally:
        page.close(); page.deleteLater(); app.processEvents()


def test_no_library_dataset_offers_one_visible_canonical_chooser(tmp_path,monkeypatch):
    app=QApplication.instance() or QApplication([])
    state=AppState(settings=AppSettings(),knowledge=TagDatabase(tmp_path/"tags.json"))
    page=module.DatasetPage(state,defer_expensive_initialization=True)
    requests=[]
    page.change_library.connect(lambda:requests.append("choose"))
    try:
        page.resize(1220,850);page.show();app.processEvents()
        page._set_summary_visible(True,persist=False)
        page.set_dataset(None);app.processEvents()
        assert page.no_library_panel.isVisible()
        assert not page.header.subtitle.isVisible()
        assert page.choose_libraries_button.isVisible()
        assert not page.retry_search_row.isVisible()
        assert not page.gallery_scroll.isVisible()
        assert not page.inspector.isVisible()
        QTest.mouseClick(page.choose_libraries_button,Qt.LeftButton)
        assert requests==["choose"]
        library=tmp_path/"Library";library.mkdir()
        profile=state.settings.select_library_root(library)
        state.dataset.configure(
            state.settings.library_registry(),preferred_library_id=profile.stable_id,
            scope_library_ids=(),
        )
        state.dataset.manager(profile.stable_id).load(library)
        state.dataset.set_library_availability(profile.stable_id,"current")
        page.set_dataset(state.dataset);page.render_page();app.processEvents()
        for _ in range(150):
            if not page._dataset_search_pending_text():break
            QTest.qWait(20)
        page.render_page();app.processEvents()
        assert not page.no_library_panel.isVisible()
        assert page.empty_library_panel.isVisible()
        assert page.open_ingest_button.isVisible()
        assert page.empty_choose_libraries_button.isVisible()
        assert not page.refresh_empty_libraries_button.isVisible()
        assert not page.gallery_scroll.isVisible()
        assert not page.workflow_tabs.isVisible()
        assert not page.result_label.isVisible()
        assert not page.gallery_toolbar.isVisible()
        assert not page.inspector.isVisible()
        state.dataset.set_library_availability(profile.stable_id,"checking")
        page.render_page();app.processEvents()
        assert "Checking" in page.empty_library_panel.title_label.text()
        assert not page.retry_search_row.isVisible()
        assert not page.open_ingest_button.isVisible()
        assert not page.refresh_empty_libraries_button.isVisible()
        state.dataset.set_library_availability(profile.stable_id,"unavailable")
        page.render_page();app.processEvents()
        assert page.refresh_empty_libraries_button.isVisible()
        assert not page.open_ingest_button.isVisible()
        assert not page.retry_search_row.isVisible()
        state.dataset.set_library_availability(profile.stable_id,"current")
        page.render_page();app.processEvents()
        state.dataset.manager(profile.stable_id).images.append(library/"synthetic.png")
        page.render_page();page.update_responsive_layout();app.processEvents()
        assert page._has_dataset_images
        assert not page.empty_library_panel.isVisible()
        assert page.empty_results_panel.isVisible()
        assert not page.gallery_scroll.isVisible()
        assert not page.browse_stage_button.isVisible()
        state.dataset.set_library_availability(profile.stable_id,"checking")
        page.render_page();app.processEvents()
        assert "still checking" in page.empty_results_panel.text()
        assert not page.browse_stage_button.isVisible()
        state.dataset.set_library_availability(profile.stable_id,"unavailable")
        page.render_page();app.processEvents()
        assert page.refresh_results_button.isVisible()
        assert "unavailable" in page.empty_results_panel.text()
        state.dataset.set_library_availability(profile.stable_id,"current")
        page.render_page();app.processEvents()
        assert page.workflow_tabs.isVisible()
        assert page._summary_visible
        assert page.width()>=1100
        assert not page._dataset_narrow_layout
        for _ in range(20):
            if page.inspector.isVisible():break
            QTest.qWait(25)
        assert page.inspector.isVisible()
    finally:
        page.close();page.deleteLater();app.processEvents()


def test_dataset_preparation_emphasis_follows_inspected_single_selection(prepared_inputs,monkeypatch):
    app=QApplication.instance() or QApplication([])
    state,*_=prepared_inputs
    page=module.DatasetPage(state,defer_expensive_initialization=True)
    first=Path("synthetic-library/first.png")
    second=Path("synthetic-library/second.png")
    try:
        monkeypatch.setattr(module.DatasetPage,"_storage_writable",lambda *_args:True)
        monkeypatch.setattr(module.DatasetPage,"current_stage",lambda *_args:"partial")
        monkeypatch.setattr(page,"preparation_paths",lambda:[Path(value) for value in page.batch_selected] or [first, second])
        page.update_selection_controls()
        assert page.preparation_controls._scope_description == "all 2 images in Partially Prepared"
        page.current_path=first
        page.batch_selected={str(first)}
        page.update_selection_controls()
        assert page.preparation_controls.action_button.property("secondaryLauncher") is True
        assert page.preparation_controls.action_button.text()=="Prepare Selected (1)"
        page.batch_selected={str(first),str(second)}
        page.update_selection_controls()
        assert page.preparation_controls.action_button.property("secondaryLauncher") is False
        page.batch_selected={str(second)}
        page.update_selection_controls()
        assert page.preparation_controls.action_button.property("secondaryLauncher") is False
    finally:
        page.close(); page.deleteLater(); app.processEvents()


def test_dataset_only_offers_page_selection_when_it_differs_from_all_results(prepared_inputs, tmp_path, monkeypatch):
    # This fixture supplies a settled gallery result directly.
    monkeypatch.setattr(module.DatasetPage, "_dataset_search_results_ready", lambda _page: True)
    app = QApplication.instance() or QApplication([])
    state, *_ = prepared_inputs
    state.settings.gallery_page_size = 12
    page = module.DatasetPage(state, defer_expensive_initialization=True)
    try:
        page.resize(1220, 850)
        page.show()
        library = tmp_path / "Library"
        library.mkdir()
        profile = state.settings.select_library_root(library)
        state.dataset.configure(state.settings.library_registry(), preferred_library_id=profile.stable_id)
        state.dataset.manager(profile.stable_id).load(library)
        state.dataset.set_library_availability(profile.stable_id, "current")
        page.set_dataset(state.dataset)
        results = [library / f"synthetic-{index}.png" for index in range(13)]
        sample = QImage(16, 16, QImage.Format_RGB32)
        sample.fill(Qt.GlobalColor.blue)
        assert sample.save(str(results[0]))
        state.dataset.manager(profile.stable_id).images.extend(results)
        page.filtered = results[:1]
        page.render_page()
        assert not page.select_page_button.isVisible() and not page.select_all_button.isVisible()
        page.filtered = results[:2]
        page.render_page()
        assert not page.select_page_button.isVisible()
        assert page.select_all_button.isVisible()
        assert page.select_all_button.text() == "Select All (2)"

        page.filtered = results
        page.render_page()
        assert page.select_page_button.isVisible()
        assert page.select_page_button.text() == "Select Page (12)"
        assert page.select_all_button.text() == "Select All (13)"
        assert page.width() >= 1100 and page.preparation_controls.summary.wordWrap()
        assert not page.clear_selection_button.isVisible()

        QTest.mouseClick(page.select_page_button, Qt.LeftButton)
        assert len(page.batch_selected) == 12
        assert not page.select_page_button.isVisible() and page.select_all_button.isVisible()
        selection_before_paging = set(page.batch_selected)
        page.activateWindow()
        page.next.setFocus(Qt.TabFocusReason)
        app.processEvents()
        assert app.focusWidget() is page.next
        QTest.keyClick(app.focusWidget(), Qt.Key_Space)
        assert page.page_label.text() == "Page 2 of 2"
        assert not page.select_all_button.isVisible() and not page.select_page_button.isVisible()
        assert app.focusWidget() is page.previous
        QTest.keyClick(app.focusWidget(), Qt.Key_Space)
        assert page.page_label.text() == "Page 1 of 2"
        assert app.focusWidget() is page.next
        assert page.batch_selected == selection_before_paging
        page.update_responsive_layout()

        assert page.inspector.isVisible()
        assert page.inspector_title.text() == "Choose an image to inspect"
        assert not any(widget.isVisible() for widget in (
            page.image_name, page.tabs, page.editor_hint, page.inspector_actions,
        ))
        page.inspect_image(str(results[0]), record=module.ImageRecord(results[0]))
        page.update_responsive_layout()
        assert page.current_path == results[0]
        assert page.inspector_title.text() == "Inspect image"
        assert all(widget.isVisible() for widget in (
            page.image_name, page.tabs, page.editor_hint, page.inspector_actions,
        ))
        assert results[0].name in page.image_name.text()
        assert page.batch_selected == selection_before_paging
        # This fixture replaces the projection with an already-settled result.
        page._invalidate_dataset_search()
        page._invalidate_workflow_work()
        page.filtered = results[1:]
        page.render_page()
        page.update_responsive_layout()
        assert page.current_path is None and page.inspector.isVisible()
        assert page.inspector_title.text() == "Choose an image to inspect"
        assert not any(widget.isVisible() for widget in (
            page.image_name, page.tabs, page.editor_hint, page.inspector_actions,
        ))
        assert page.batch_selected == selection_before_paging
        page.filtered = results
        page.render_page()

        page.mark_batch_image(str(results[0]), False)
        assert not page.select_page_button.isVisible() and page.select_all_button.isVisible()

        page.replace_batch_selection(results)
        assert not page.select_page_button.isVisible() and not page.select_all_button.isVisible()
        assert page.clear_selection_button.isVisible()
        page.mark_batch_image(str(results[0]), False)
        assert not page.select_page_button.isVisible() and not page.select_all_button.isVisible()

        page.filtered = results[:2]
        page.render_page()
        assert not page.select_page_button.isVisible() and not page.select_all_button.isVisible()
        page.mark_batch_image(str(results[0]), True)
        assert page.batch_selected == {str(path) for path in results}
        assert not page.select_all_button.isVisible()
        QTest.mouseClick(page.clear_selection_button, Qt.LeftButton)
        assert not page.batch_selected and page.select_all_button.isVisible()
        assert not page.clear_selection_button.isVisible()
    finally:
        page.close()
        page.deleteLater()
        app.processEvents()


def test_page_rejects_stale_preparation_before_construction(prepared_inputs):
    state,*_=prepared_inputs
    preparation=module.prepare_dataset_page(state)
    state.settings.ignored_plain_language_sentences=["Changed before adoption"]
    with pytest.raises(RuntimeError,match="changed"):
        module.DatasetPage(state,preparation=preparation)


def test_context_checkpoint_preserves_fingerprint_and_can_cancel(tmp_path):
    from core.image_workflow_state import ImageWorkflowStateService
    state=AppState(settings=AppSettings(),knowledge=TagDatabase(tmp_path/"tags.json"))
    service=ImageWorkflowStateService(state.knowledge)
    state.knowledge._loaded_bytes=b'{"tags":[{"id":"synthetic","seen_count":12,"unknown":"retained"}]}'
    expected=service.context_fingerprint()
    del state.knowledge._workflow_digest_cache
    checkpoint=Mock()
    assert service.context_fingerprint(checkpoint=checkpoint)==expected
    assert checkpoint.call_count==4
    def cancel():
        raise InterruptedError("Synthetic cancellation")
    with pytest.raises(InterruptedError,match="Synthetic cancellation"):
        service.context_fingerprint(checkpoint=cancel)
