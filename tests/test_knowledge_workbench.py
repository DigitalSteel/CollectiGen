from __future__ import annotations

import time
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

# Each case owns its synthetic Qt windows; closed widgets must not accumulate
# event filters and deferred callbacks into later real-modal cases.
pytestmark=pytest.mark.usefixtures("qt_test_scope")


class ImmediatePool:
    @staticmethod
    def start(task):task.run()


@pytest.mark.parametrize("nested",[False,True])
@pytest.mark.parametrize("details",["",'{"source": "<untrusted> & synthetic"}\n'*150])
def test_provenance_action_shows_complete_read_only_records(monkeypatch,nested,details):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtCore import QRect
    from PySide6.QtWidgets import QApplication,QDialog,QDialogButtonBox,QLabel,QTextEdit,QWidget
    from qt_app.knowledge_page import KnowledgePage

    app=QApplication.instance() or QApplication([])
    page=QWidget()
    page.tag_provenance=QLabel("Synthetic knowledge source",page)
    page._tag_provenance_details=details
    page._active_tag_editor_dialog=QDialog(page) if nested else None
    parent=page._active_tag_editor_dialog or page
    monkeypatch.setattr(parent,"screen",lambda:SimpleNamespace(availableGeometry=lambda:QRect(0,0,1920,1080)))
    inspected=[]

    def inspect(dialog):
        dialog.show(); app.processEvents()
        assert dialog.parentWidget() is parent
        records=dialog.findChild(QTextEdit)
        assert records.isVisible() and records.isReadOnly()
        assert records.toPlainText()==(details or "No recorded provenance.")
        assert records.width()>500 and records.height()>250
        assert dialog.width()<=1920 and dialog.height()<=1080
        if details:
            assert records.verticalScrollBar().maximum()>0
        buttons=dialog.findChild(QDialogButtonBox)
        assert len(buttons.buttons())==1
        buttons.button(QDialogButtonBox.Close).click()
        assert not dialog.isVisible()
        inspected.append(True)
        return QDialog.Rejected

    monkeypatch.setattr(QDialog,"exec",inspect)
    KnowledgePage.view_tag_provenance(page)
    assert inspected and page._tag_provenance_details==details
    page.close()


def test_incremental_result_model_bounds_twenty_thousand_stable_rows(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from qt_app.components import IncrementalResultModel,IncrementalResultRow

    app=QApplication.instance() or QApplication([])
    rows=[IncrementalResultRow(f"tag_{index}",(f"tag {index:05d}","Category","Structured")) for index in range(20_000)]
    model=IncrementalResultModel(("SDXL Tag","Category","Status"),page_size=200)
    started=time.perf_counter(); model.set_rows(rows); first_elapsed=time.perf_counter()-started
    assert model.rowCount()==200 and model.total_count==20_000 and model.has_more
    assert first_elapsed<0.2
    started=time.perf_counter(); model.fetch_more(); fetch_elapsed=time.perf_counter()-started
    assert model.rowCount()==400 and fetch_elapsed<0.2
    model.set_rows(rows,preserve_count=400,ensure_ids=("tag_19999",))
    assert model.rowCount()==20_000 and model.index_for_id("tag_19999").isValid()


def test_modifier_slot_picker_keeps_twenty_thousand_values_visually_bounded(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from core.knowledge_engine import ModifierValue
    from qt_app.tag_relationship_editor import ModifierSlotEditor

    app=QApplication.instance() or QApplication([])
    editor=ModifierSlotEditor()
    definitions={"modifier_color":[
        ModifierValue(
            f"color_{index:05d}",f"reviewed color {index:05d}","modifier_color",
        )
        for index in range(20_001)
    ]}

    started=time.perf_counter()
    editor.configure(
        ("modifier_color",),definitions,labels={"modifier_color":"Color"},
    )
    elapsed=time.perf_counter()-started

    box=editor.slot_box("modifier_color")
    assert box is not None and box.count()==20_002
    assert box.maxVisibleItems()==12
    assert box.findData("color_20000")>=0
    assert elapsed<3.0
    editor.close(); app.processEvents()


def _knowledge_page(monkeypatch,tmp_path,*,tag_count=450,ui_settings=None,include_tag_editor=True,timings=None,bound=False):
    from core import EventBus,TagDatabase,TagRecord
    import qt_app.knowledge_page as knowledge_module
    import qt_app.system_knowledge_maintenance_widget as maintenance_module

    production_defaults=knowledge_module.DEFAULTS_DIR
    monkeypatch.setattr(knowledge_module,"CATEGORIES_PATH",tmp_path/"categories.json")
    monkeypatch.setattr(knowledge_module,"PATTERNS_PATH",tmp_path/"patterns.json")
    monkeypatch.setattr(knowledge_module,"USER_DATA_DIR",tmp_path/"user")
    monkeypatch.setattr(knowledge_module,"RELATIONSHIPS_PATH",tmp_path/"user"/"relationships.json")
    monkeypatch.setattr(knowledge_module,"CONSUMER_POLICIES_PATH",tmp_path/"user"/"consumer_policies.json")
    monkeypatch.setattr(knowledge_module.QThreadPool,"globalInstance",staticmethod(lambda:ImmediatePool()))
    tag_path=tmp_path/"user"/"tags.json"
    tag_path.parent.mkdir(exist_ok=True)
    from core.automation_rule_conversion import RulePairAdmission
    knowledge=TagDatabase(tag_path,rule_pair_admission=RulePairAdmission(tag_path.parent) if bound else None)
    if tag_count>1_000:
        knowledge.tags={
            f"workbench_tag_{index:04d}":TagRecord(
                id=f"workbench_tag_{index:04d}",
                display=f"workbench tag {index:04d}",
                category="image" if index!=1 else "appearance_body",
            )
            for index in range(tag_count)
        }
        knowledge._rebuild_lookup()
    else:
        for index in range(tag_count):knowledge.add_known_tag(f"workbench tag {index:04d}",category="image" if index!=1 else "appearance_body")
    knowledge.save()
    category_payload=json.loads(
        (production_defaults/"categories.json").read_text(encoding="utf-8")
    )
    for item in category_payload.get("categories",()):
        if str(item.get("base_tag_id") or "") not in knowledge.tags:
            item.pop("base_tag_id",None)
            item["base_tag_policy"]="inherit" if item.get("parent_id") else "none"
    isolated_defaults=tmp_path/"defaults"
    isolated_defaults.mkdir(exist_ok=True)
    isolated_category_defaults=isolated_defaults/"categories.json"
    isolated_category_defaults.write_text(
        json.dumps(category_payload,indent=2,ensure_ascii=False)+"\n",encoding="utf-8"
    )
    for name in (
        "patterns.json","modifiers.json","concepts.json",
        "foundation_tags.json","community_tags.json","promoted_tags.json",
        "automation_rules.json","consumer_policies.json",
    ):
        source=production_defaults/name
        if source.exists():
            isolated_defaults.joinpath(name).write_bytes(source.read_bytes())
    isolated_defaults.joinpath("relationships.json").write_text(
        '{"schema_version": 1, "relationships": []}\n',encoding="utf-8",
    )
    monkeypatch.setattr(knowledge_module,"DEFAULTS_DIR",isolated_defaults)
    monkeypatch.setattr(maintenance_module,"DEFAULTS_DIR",isolated_defaults)
    monkeypatch.setattr(
        maintenance_module,"CATEGORIES_PATH",tmp_path/"categories.json"
    )
    monkeypatch.setattr(
        maintenance_module,"DISCOVERED_TAGS_PATH",tmp_path/"discovered.json"
    )
    monkeypatch.setattr(
        maintenance_module.QThreadPool,"globalInstance",
        staticmethod(lambda:ImmediatePool()),
    )
    production_category_registry=knowledge_module.CategoryRegistry
    class IsolatedCategoryRegistry(production_category_registry):
        def __init__(self,_default_path,user_path):
            super().__init__(isolated_category_defaults,user_path)
    monkeypatch.setattr(knowledge_module,"CategoryRegistry",IsolatedCategoryRegistry)
    state=SimpleNamespace(
        knowledge=knowledge,
        dataset=SimpleNamespace(index=None),
        events=EventBus(),
        settings=SimpleNamespace(ignored_plain_language_sentences=()),
        begin_long_operation=lambda _owner,_message:(True,None),
        finish_long_operation=lambda _owner:None,
    )
    started=time.perf_counter()
    page=knowledge_module.KnowledgePage(state,ui_settings=ui_settings)
    if timings is not None:
        timings["construction"]=time.perf_counter()-started
    if include_tag_editor:
        page._ensure_tag_editor()
    return page,tag_path,knowledge_module


def test_canvas_copy_names_uses_current_selection_without_writes(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    app=QApplication.instance() or QApplication([])
    page,tag_path,_=_knowledge_page(monkeypatch,tmp_path,tag_count=5)
    page.show(); app.processEvents()
    try:
        workspace=page.category_workspace
        workspace.restore_navigation_context(("category","image"))
        chips=workspace.membership_chips._chips
        names=(chips[0].value,chips[2].value)
        before=tag_path.read_bytes()
        workspace.membership_chips.select_values(names)
        workspace._populate_actions_menu()
        action=next(a for a in workspace.actions_menu.actions() if a.text()=="Copy Selected Tag Names")
        assert action.isEnabled()
        action.trigger()
        assert app.clipboard().text()=="\n".join(names)
        assert workspace.membership_chips.selected_values()==names
        assert tag_path.read_bytes()==before and not workspace.session.has_changes
        menu=workspace._membership_context_menu(chips[0])
        assert any(a.text()==action.text() and a.isEnabled() for a in menu.actions())
        workspace.membership_chips.select_values(())
        workspace._populate_actions_menu()
        assert not next(a for a in workspace.actions_menu.actions() if a.text()=="Copy Selected Tag Names").isEnabled()
        workspace._copy_selected_membership_names()
        assert app.clipboard().text()=="\n".join(names)
        menu.deleteLater()
    finally:
        page.close(); app.processEvents()


def test_exact_search_opens_tag_or_alias_once_and_respects_review_scope(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    app=QApplication.instance() or QApplication([])
    page,tag_path,_=_knowledge_page(monkeypatch,tmp_path,tag_count=5)
    page.show(); app.processEvents()
    try:
        workspace=page.category_workspace
        record=workspace.session.all_tags()[0]
        original_names=page.tags.identity_names
        monkeypatch.setattr(page.tags,"identity_names",lambda item: (*original_names(item),"exact alias") if item.id==record.id else original_names(item))
        opened=[]
        monkeypatch.setattr(page,"_open_tag_details",opened.append)
        before=tag_path.read_bytes()
        for query in (record.display,"EXACT ALIAS"):
            page.knowledge_search.setText(query)
            page.knowledge_search.returnPressed.emit()
        assert opened==[record.id,record.id]
        assert workspace.selected_key==("category",record.category)
        assert tuple(tag.id for tag in workspace._membership_records())==(record.id,)
        page.knowledge_search.setText("workbench tag")
        page.knowledge_search.returnPressed.emit()
        assert len(opened)==2
        workspace.set_review_filter("needs_organization",(),"Needs organization")
        page.knowledge_search.setText(record.display)
        page.knowledge_search.returnPressed.emit()
        assert len(opened)==2 and tag_path.read_bytes()==before
    finally:
        page.close(); app.processEvents()


@pytest.mark.parametrize("review_id",["sensitivity","missing_relationships"])
def test_empty_review_search_clears_inspector_and_history_restore(monkeypatch,tmp_path,review_id):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    app=QApplication.instance() or QApplication([])
    page,_,_=_knowledge_page(monkeypatch,tmp_path,tag_count=5)
    page.show(); app.processEvents()
    try:
        workspace=page.category_workspace
        record=next(tag for tag in workspace.session.all_tags() if tag.category=="image")
        workspace.set_review_filter(review_id,(record.id,),"Synthetic review")
        workspace.restore_navigation_context(("category","image"),(record.id,))
        workspace.search.setText("no such synthetic tag")
        workspace._search_timer.stop(); workspace._apply_search()
        assert workspace.structure_tree.topLevelItemCount()==0
        assert workspace.selected_key is None and not workspace._membership_records()
        assert not workspace.add_tag_button.isEnabled()
        assert workspace._gallery_context_key is None
        assert workspace.review_category_base_button.isHidden()
        assert "stays visible" not in workspace.review_filter_summary.text()
        assert workspace.restore_navigation_context(("category","image"),(record.id,)) is None
        assert workspace.selected_key is None and not workspace._membership_records()
        workspace.search.clear()
        workspace.restore_navigation_context(("category","image"),(record.id,))
        assert workspace.selected_key==("category","image")
        assert tuple(tag.id for tag in workspace._membership_records())==(record.id,)
    finally:
        page.close(); app.processEvents()


def test_workspace_refresh_error_is_visible_and_retry_clears_error(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    app=QApplication.instance() or QApplication([])
    page,_,_=_knowledge_page(monkeypatch,tmp_path,tag_count=5)
    page.show(); app.processEvents()
    try:
        page._category_refresh_task=None
        page._category_workspace_refresh_failed(None,"Synthetic <unavailable> authority")
        assert page._category_refresh_error.isVisible()
        assert page._category_refresh_error.text()=="Synthetic <unavailable> authority"
        assert page._category_refresh_retry.isEnabled()
        page._category_refresh_retry.click(); app.processEvents()
        assert page._category_refresh_error.isHidden()
        assert page.workbench.isEnabled()
    finally:
        page.close(); app.processEvents()


def _review_all_values(page,record,*groups):
    from core.allowed_dimension_policy import (
        AllowedDimensionPolicyUpdate,AllowedDimensionValueScope,VALUE_SCOPE_ALL,
    )
    service=page._modifier_policy_service; current=service.effective_for_tag(record.id)
    ordered=tuple(page.foundation.ordered_modifier_groups(groups,page.categories))
    service.apply(
        {record.id:AllowedDimensionPolicyUpdate(
            ordered,tuple(AllowedDimensionValueScope(group,VALUE_SCOPE_ALL) for group in ordered),
        )},expected_fingerprints={record.id:current.record_fingerprint},
    )
    page._reload_modifier_roles()


def test_initial_tag_encyclopedia_defers_hidden_editor_and_caption_order(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication

    app=QApplication.instance() or QApplication([]); timings={}
    page,_,_=_knowledge_page(
        monkeypatch,tmp_path,tag_count=12_000,
        include_tag_editor=False,timings=timings,
    )
    try:
        page.show(); app.processEvents()
        assert timings["construction"]<4.0
        assert page.tag_scope_page is None
        assert not page.category_workspace._sequence_ready
        assert page.category_workspace.sequence.tree.topLevelItemCount()==0
        assert page.category_workspace.selected_key is None
        assert page.category_workspace.detail_title.text()=="Find a Tag or Browse Categories"
        assert page.category_workspace.initial_actions.isVisible()
        assert not page.category_workspace.membership_chips.isVisible()
        assert not page.category_workspace.gallery.isVisible()
        started=time.perf_counter()
        counts=page.local_discovery_review_counts()
        report_elapsed=time.perf_counter()-started
        assert set(counts)=={"needs_organization","missing_relationships"}
        assert report_elapsed<2.0
    finally:
        page.close(); app.processEvents()


def test_prepared_tag_encyclopedia_reuses_background_structure_index(
    monkeypatch,tmp_path,
):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication

    app=QApplication.instance() or QApplication([])
    seed_page,_,module=_knowledge_page(
        monkeypatch,tmp_path,tag_count=450,include_tag_editor=False,
    )
    state=seed_page.state
    seed_page.close(); app.processEvents()

    preparation=module.prepare_knowledge_page(state)
    page=module.KnowledgePage(state,preparation=preparation)
    page.show(); app.processEvents()
    try:
        cache=page.category_workspace._structure_search_cache
        assert cache[3] is preparation.category_structure_search_index[0]
        assert page.category_workspace.selected_key is None
        assert page.category_workspace.detail_title.text()=="Find a Tag or Browse Categories"
        assert page.category_workspace.initial_actions.isVisible()
        assert not page.category_workspace.membership_chips.isVisible()
        assert not page.category_workspace.gallery.isVisible()
        import os
        capture_root=os.environ.get("COLLECTIGEN_TAG_FIRST_ENTRY_CAPTURE_DIR")
        if capture_root:
            from PySide6.QtGui import QFont,QFontDatabase
            from qt_app.theme import apply_theme
            output=Path(capture_root); output.mkdir(parents=True,exist_ok=True)
            if os.name=="nt":
                font_root=Path(os.environ.get("WINDIR","C:/Windows"))/"Fonts"
                for font_name in ("segoeui.ttf","segoeuib.ttf"):
                    assert QFontDatabase.addApplicationFont(str(font_root/font_name))>=0
                app.setFont(QFont("Segoe UI",10))
            page.resize(1920,1040)
            for theme in ("dark","light"):
                apply_theme(app,theme,False); app.processEvents()
                assert page.grab().save(str(output/f"prepared_tag_first_entry_{theme}.png"))
        page.category_workspace.find_tag_button.click(); app.processEvents()
        assert page.knowledge_search.hasFocus()
        page.category_workspace.browse_categories_button.click(); app.processEvents()
        assert page.category_workspace.structure_tree.hasFocus()
        assert page.category_workspace.selected_key is None
    finally:
        page.close(); app.processEvents()


def test_tags_scope_fetches_incrementally_and_preserves_stable_selection(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtCore import QItemSelectionModel
    from PySide6.QtWidgets import QApplication

    app=QApplication.instance() or QApplication([]); page,_,_=_knowledge_page(monkeypatch,tmp_path); page.show(); app.processEvents()
    try:
        assert page.tag_model.total_count==450 and page.tag_model.rowCount()==page.TAG_PAGE_SIZE
        assert page.tag_results.text()=="Showing 200 of 450 matching SDXL Tags. Load more to continue."
        assert page.tag_load_more_button.text()=="Load 200 More…"
        page.tag_load_more_button.click(); app.processEvents(); assert page.tag_model.rowCount()==400
        selected_id=page.tag_model.stable_id(page.tag_model.index(350,0)); index=page.tag_model.index_for_id(selected_id); selection=page.tag_list.selectionModel()
        selection.clearSelection(); selection.select(index,QItemSelectionModel.Select|QItemSelectionModel.Rows); selection.setCurrentIndex(index,QItemSelectionModel.NoUpdate)
        page.refresh_tags(); app.processEvents()
        assert selected_id in page.selected_tag_ids() and page.tag_model.index_for_id(selected_id).isValid()
        assert page.tag_model.rowCount()>=400
    finally:
        page.close(); app.processEvents()


def test_tag_details_routes_pending_attributed_meaning_to_exact_review_question(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from core import ReviewTaskDatabase,TAG_MEANING_TASK_TYPE

    app=QApplication.instance() or QApplication([])
    page,_,_module=_knowledge_page(monkeypatch,tmp_path,tag_count=4)
    reviews=ReviewTaskDatabase(tmp_path/"user"/"tasks.json")
    record=page.tags.find("workbench tag 0000")
    task=reviews.add_task(
        task_type=TAG_MEANING_TASK_TYPE,
        title="Review Meaning & Usage for workbench tag 0000",
        source_key="tag_meaning:workbench:one",
        details={"tag_id":record.id,"tag":record.display,"variants":[]},
    )
    reviews.save(); page.state.reviews=reviews
    requested=[]; page.review_meaning_proposals_requested.connect(requested.append)
    try:
        page.show_tag(page.tag_model.index_for_id(record.id)); app.processEvents()
        assert page.tag_meaning_review_button.isEnabled()
        assert not page.tag_meaning_review_button.isHidden()
        assert "1 attributed update" in page.tag_meaning_review_status.text()
        assert page.tag_meaning_review_button.accessibleDescription()
        page.tag_meaning_review_button.click(); app.processEvents()
        assert requested==[task.id]
    finally:
        page.close(); app.processEvents()


def test_tag_details_routes_pending_broader_tag_to_exact_review_question(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from core import ReviewTaskDatabase,TAG_BROADER_PROPOSAL_TASK_TYPE

    app=QApplication.instance() or QApplication([])
    page,_,_module=_knowledge_page(monkeypatch,tmp_path,tag_count=4)
    reviews=ReviewTaskDatabase(tmp_path/"user"/"tasks.json")
    record=page.tags.find("workbench tag 0000")
    task=reviews.add_task(
        task_type=TAG_BROADER_PROPOSAL_TASK_TYPE,
        title="Review Broader Tag for workbench tag 0000",
        source_key="tag_broader:workbench:one",
        details={
            "tag_id":record.id,"tag":record.display,
            "target_id":"workbench_tag_0001","target":"workbench tag 0001",
        },
    )
    reviews.save(); page.state.reviews=reviews
    requested=[]; page.review_broader_proposals_requested.connect(requested.append)
    try:
        page.resize(1920,1080); page.show(); app.processEvents()
        page.show_tag(page.tag_model.index_for_id(record.id)); app.processEvents()
        assert not page.tag_broader_review_host.isHidden()
        assert page.tag_broader_review_button.isEnabled()
        assert "1 exact Broader Tag proposal" in page.tag_broader_review_status.text()
        assert page.tag_broader_review_button.accessibleDescription()
        relationships_index=next(
            index for index in range(page.tag_editor_tabs.count())
            if page.tag_editor_tabs.tabText(index)=="Relationships"
        )
        page.tag_editor_tabs.setCurrentIndex(relationships_index); app.processEvents()
        button_bottom=page.tag_broader_review_button.mapTo(
            page,page.tag_broader_review_button.rect().bottomLeft(),
        ).y()
        assert button_bottom<=page.height()
        page.tag_broader_review_button.click(); app.processEvents()
        assert requested==[task.id]
    finally:
        page.close(); app.processEvents()


def test_category_base_candidate_handoff_opens_exact_category_editor_context(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication

    app=QApplication.instance() or QApplication([])
    page,_,_module=_knowledge_page(monkeypatch,tmp_path,tag_count=4)
    record=next(iter(page.tags.tags.values()))
    opened=[]
    page.category_workspace._focus_category_details=lambda:opened.append((
        page.category_workspace.selected_key,
        dict(page.category_workspace._category_base_review_context),
    ))
    scope={
        "origin":"category_base_discovery","selected_kind":"category",
        "selected_id":record.category,"category_id":record.category,
        "category":"Other","category_path":"Other",
        "target_id":record.id,"target":record.display,
        "evidence_label":"Exact canonical Tag name",
        "before":"Derived fallback","after":"Canonical authority",
        "affected_direct_member_count":3,"descendant_category_count":0,
        "tag_specific_base_override_count":1,
    }
    try:
        assert page.open_review_view("category_base_candidate",scope)
        app.processEvents()
        assert opened==[(
            ("category",record.category),scope,
        )]
        assert page.workspace_stack.currentWidget() is page.workbench
    finally:
        page.close(); app.processEvents()


def test_multi_tag_category_change_saves_one_previewed_workspace_transaction(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtCore import QItemSelectionModel
    from PySide6.QtWidgets import QApplication
    from core import TagDatabase

    app=QApplication.instance() or QApplication([]); page,tag_path,_=_knowledge_page(monkeypatch,tmp_path); page.show(); app.processEvents()
    try:
        ids=[page.tag_model.stable_id(page.tag_model.index(row,0)) for row in (0,1)]; selection=page.tag_list.selectionModel(); selection.clearSelection()
        for stable_id in ids:selection.select(page.tag_model.index_for_id(stable_id),QItemSelectionModel.Select|QItemSelectionModel.Rows)
        selection.setCurrentIndex(page.tag_model.index_for_id(ids[0]),QItemSelectionModel.NoUpdate); page._tag_selection_changed()
        assert page.tag_selection_status.text()=="2 SDXL Tags selected" and page.tag_selection_status.accessibleName()=="2 SDXL Tags selected" and page.tag_change_category_button.isEnabled()
        assert not page.tag_editor_tabs.isEnabled() and "exactly these highlighted rows" in page.tag_multi_selection_notice.text()
        target=page.categories.find_id_by_label("Composition"); assert target
        monkeypatch.setattr(page,"_choose_tag_category_change",lambda records:target)
        before={stable_id:TagDatabase(tag_path).tags[stable_id].category for stable_id in ids}
        page.change_selected_tag_categories(); app.processEvents(); workspace=page.category_workspace
        assert page._workbench_scope()=="categories" and not workspace.has_unsaved_changes() and workspace.session.can_undo
        assert all(workspace.session._state.tags[stable_id].category==target for stable_id in ids)
        assert all(TagDatabase(tag_path).tags[stable_id].category==target for stable_id in ids)
        workspace._undo(); app.processEvents()
        assert {stable_id:TagDatabase(tag_path).tags[stable_id].category for stable_id in ids}==before
        workspace._redo(); app.processEvents()
        assert all(TagDatabase(tag_path).tags[stable_id].category==target for stable_id in ids)
    finally:
        page.close(); app.processEvents()


def test_tag_category_change_preview_discloses_distribution_and_noop(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication,QLabel

    app=QApplication.instance() or QApplication([]); page,_,module=_knowledge_page(monkeypatch,tmp_path,tag_count=2)
    try:
        records=list(page.tags.tags.values()); dialog=module.TagCategoryChangeDialog(records,page.categories)
        selected=next(label for label in dialog.findChildren(QLabel) if label.accessibleName().startswith("Selected SDXL Tags:"))
        assert all(record.display in selected.accessibleName() for record in records)
        summary=next(label for label in dialog.findChildren(QLabel) if label.accessibleName().startswith("Current category distribution:"))
        assert "Appearance" in summary.accessibleName() and "Image" in summary.accessibleName()
        target=page.categories.find_id_by_label("Composition"); dialog.category.setCurrentIndex(dialog.category.findData(target)); dialog._update_preview()
        assert "2 of 2 selected SDXL Tags will move" in dialog.preview.text() and "saves one atomic" in dialog.preview.text() and dialog.stage_button.isEnabled()
        same=module.TagCategoryChangeDialog((records[0],),page.categories); same.category.setCurrentIndex(same.category.findData(records[0].category)); same._update_preview()
        assert "already belong" in same.preview.text() and not same.stage_button.isEnabled()
    finally:
        page.close(); app.processEvents()


def test_category_add_tag_picker_searches_all_categories_and_prevents_duplicate_creation(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication

    app=QApplication.instance() or QApplication([]); page,_,module=_knowledge_page(monkeypatch,tmp_path,tag_count=4)
    try:
        target=page.categories.find_id_by_label("Composition"); record=page.tags.find("workbench tag 0000"); record.aliases=["alternate workbench name"]; page.tags._rebuild_lookup(); page.tags.save(); page.category_workspace.reload_from_live()
        dialog=module.AddTagToCategoryDialog(page.category_workspace.session.all_tags(),page.category_workspace.session,target,ignored_names=(record.display,),removed_tag_ids=("retired_tag",))
        dialog.search.setText("alternate workbench name"); app.processEvents()
        assert dialog.results.topLevelItemCount()==1 and dialog.results.topLevelItem(0).data(0,Qt.UserRole)==record.id
        assert dialog.results.topLevelItem(0).text(2)=="Image" and "Always ignored" in dialog.results.topLevelItem(0).text(3)
        assert "already identifies known vocabulary" in dialog.create_status.text() and not dialog.create_button.isEnabled()
        dialog.results.topLevelItem(0).setSelected(True); dialog._update_actions(); assert dialog.move_button.isEnabled()

        ambiguous=page.tags.find("workbench tag 0002"); ambiguous.aliases=["alternate workbench name"]
        collision=module.AddTagToCategoryDialog(page.tags.tags.values(),page.category_workspace.session,target)
        collision.search.setText("alternate workbench name"); app.processEvents()
        assert collision.results.topLevelItemCount()==2 and not collision.create_button.isEnabled()

        dialog.search.setText("retired tag"); app.processEvents()
        assert not dialog.create_button.isEnabled() and "removed System Knowledge identity" in dialog.create_status.text()
        dialog.search.setText("brand new reusable tag"); app.processEvents()
        assert dialog.results.topLevelItemCount()==0 and dialog.create_button.isEnabled()

        already=module.AddTagToCategoryDialog(page.category_workspace.session.all_tags(),page.category_workspace.session,record.category)
        already.search.setText(record.display); app.processEvents(); item=already.results.topLevelItem(0)
        assert item.text(3)=="Already here" and not (item.flags()&Qt.ItemIsSelectable) and not already.move_button.isEnabled()
    finally:
        page.close(); app.processEvents()


def test_category_add_tag_picker_restores_same_identity_and_continues(
    monkeypatch,tmp_path,
):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    import qt_app.tag_identity_review as review_module

    app=QApplication.instance() or QApplication([])
    page,_,module=_knowledge_page(monkeypatch,tmp_path,tag_count=2)
    try:
        target=page.categories.find_id_by_label("Composition")
        removed=page.tags.add_known_tag(
            "removed category tag",category="image",
        )
        page.tags.tags.pop(removed.id)
        page.tags.removed_tag_ids.add(removed.id)
        page.tags._rebuild_lookup()
        monkeypatch.setattr(
            review_module,"confirm_removed_identity_restoration",
            lambda *_args,**_kwargs:True,
        )
        dialog=module.AddTagToCategoryDialog(
            page.tags.tags.values(),page.category_workspace.session,target,
            removed_tag_ids=page.tags.removed_tag_ids,knowledge=page.tags,
            identity_recovery_resolver=(
                lambda stable_id:removed if stable_id==removed.id else None
            ),
        )
        dialog.search.setText("removed category tag"); app.processEvents()

        assert dialog.create_button.text()=="Review Removed Tag\u2026"
        assert dialog.create_button.isEnabled()
        assert removed.id in dialog.create_status.text()

        dialog._create_or_restore()

        restored=page.tags.find("removed category tag")
        assert dialog.result()==dialog.RESTORE_RESULT
        assert dialog.restored_tag_id()==removed.id
        assert restored is not None and restored.id==removed.id
        assert restored.provenance[-1]["source"]==(
            "category_membership_confirmation"
        )
    finally:
        page.close(); app.processEvents()


def test_direct_tag_creation_restores_removed_identity_and_opens_record(
    monkeypatch,tmp_path,
):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    import qt_app.tag_identity_review as review_module

    app=QApplication.instance() or QApplication([])
    page,_,_module=_knowledge_page(monkeypatch,tmp_path,tag_count=2)
    page.show(); app.processEvents()
    try:
        page.tags.removed_tag_ids.add("amity_blight")
        page.tags._rebuild_lookup(); page.tags.save()
        monkeypatch.setattr(
            review_module,"confirm_removed_identity_restoration",
            lambda *_args,**_kwargs:True,
        )
        page.new_tag(); page.tag_name.setText("amity blight")
        page._fill_category_combo(
            page.tag_category,page.categories.find_id_by_label("Composition"),
        )

        assert page.save_tag()

        restored=page.tags.find("amity blight")
        assert restored is not None and restored.id=="amity_blight"
        assert restored.category=="character_identity"
        assert page.current_tag_id==restored.id
        assert "Restored amity blight" in page.tag_save_status.text()
        assert restored.provenance[-1]["source"]==(
            "qt_knowledge_editor_restoration"
        )
    finally:
        page.close(); app.processEvents()


def test_category_add_tag_moves_complete_selection_or_prefills_explicit_creation(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication,QDialog
    from core import TagDatabase

    app=QApplication.instance() or QApplication([]); page,tag_path,module=_knowledge_page(monkeypatch,tmp_path,tag_count=4); page.show(); app.processEvents()
    target=page.categories.find_id_by_label("Composition"); selected=tuple(record.id for record in page.tags.tags.values() if record.category=="image")[:2]; captured={}
    class ExistingDialog:
        CREATE_RESULT=2
        def __init__(self,records,categories,target_category_id,**kwargs):captured.update(records=tuple(records),target=target_category_id,kwargs=kwargs)
        def exec(self):return QDialog.Accepted
        def selected_tag_ids(self):return selected
    try:
        monkeypatch.setattr(module,"AddTagToCategoryDialog",ExistingDialog); page._add_tags_to_category(target); app.processEvents()
        assert captured["target"]==target and len(captured["records"])==4
        assert all(TagDatabase(tag_path).tags[stable_id].category==target for stable_id in selected)
        assert page.category_workspace.selected_key==("category",target) and not page.category_workspace.has_unsaved_changes()

        class CreateDialog(ExistingDialog):
            def exec(self):return self.CREATE_RESULT
            def query(self):return "new swimsuit detail"
        editor={}
        monkeypatch.setattr(module,"AddTagToCategoryDialog",CreateDialog)
        def create_from_prefill(title):
            editor.update(title=title,name=page.tag_name.text(),category=page.tag_category.currentData(),status=page.tag_save_status.text())
            assert page.save_tag()
        monkeypatch.setattr(page,"_show_tag_editor_dialog",create_from_prefill)
        page._add_tags_to_category(target)
        # The verified disk write precedes bounded owner-thread adoption. Model
        # the next user edit only after the save releases the disabled editor.
        deadline=time.perf_counter()+10.0
        while page._tag_save_task is not None and time.perf_counter()<deadline:
            QTest.qWait(10)
        assert page._tag_save_task is None and page._tag_save_outcome is True
        assert page.isEnabled()
        assert editor["name"]=="new swimsuit detail" and editor["category"]==target
        assert "Nothing is saved until" in editor["status"] and editor["title"]=="New SDXL Tag — new swimsuit detail"
        assert TagDatabase(tag_path).find("new swimsuit detail").category==target

        page.tags.removed_tag_ids.add("retired_tag"); page.tags.save(); page.new_tag(); page.tag_name.setText("retired tag"); page._fill_category_combo(page.tag_category,target)
        warnings=[]; monkeypatch.setattr(module.QMessageBox,"warning",lambda *args:warnings.append(args[2]))
        assert not page.save_tag() and warnings and "removed System Knowledge identity" in warnings[-1]
        assert page.tags.find("retired tag") is None
    finally:
        page.close(); app.processEvents()


def test_contextual_image_edit_preserves_page_while_explicit_dataset_handoff_navigates(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen"); monkeypatch.setenv("TAG_MANAGER_UI_TEST","1")
    from unittest.mock import Mock
    from PySide6.QtCore import QSignalBlocker
    from PySide6.QtWidgets import QApplication
    from qt_app.main_window import TagManagerWindow

    app=QApplication.instance() or QApplication([]); window=TagManagerWindow(); dataset=Mock(); window.dataset_page=dataset; window._ensure_page=Mock()
    try:
        assert window.navigation.item(4).text()=="Tag Encyclopedia"
        blocker=QSignalBlocker(window.navigation); window.navigation.setCurrentRow(4); del blocker
        window.edit_image_data(str(tmp_path/"example.png")); app.processEvents()
        assert window.navigation.currentRow()==4 and window.stack.currentIndex()==0
        window._ensure_page.assert_not_called(); dataset.edit_gallery_image.assert_called_once_with(str(tmp_path/"example.png"))

        window.open_dataset_image(str(tmp_path/"explicit.png")); app.processEvents()
        assert window.navigation.currentRow()==2 and window.stack.currentIndex()==2
        dataset.inspect_image.assert_called_once_with(str(tmp_path/"explicit.png"))

        knowledge=Mock(); source_editor=Mock(); window.knowledge_page=knowledge; window._ensure_page.reset_mock()
        window.edit_system_tag("stable_tag_id",source_editor)
        window._ensure_page.assert_called_once_with(4)
        knowledge._open_tag_details.assert_called_once_with("stable_tag_id",source_editor)
        # Successful saves own the refresh; merely opening/closing Tag Details
        # does not rebuild the originating image editor.
        source_editor.refresh_system_knowledge.assert_not_called()

        window._ensure_page.reset_mock()
        scope={"kind":"system_knowledge","origin":"tag_encyclopedia"}
        window.open_automation_function("system_knowledge.safe_fixes",scope); app.processEvents()
        assert window.navigation.currentRow()==4
        knowledge.open_function.assert_called_once_with(
            "knowledge.system_knowledge.safe_fixes",scope,
        )

        window._ensure_page.reset_mock()
        return_scope={"kind":"system_knowledge","origin":"automation"}
        window.open_tag_encyclopedia_review("sensitivity",return_scope); app.processEvents()
        assert window.navigation.currentRow()==4
        knowledge.open_review_view.assert_called_once_with("sensitivity",return_scope)
    finally:
        window.close(); app.processEvents()


def test_main_window_prepares_cold_tag_encyclopedia_without_blocking_qt(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    monkeypatch.setenv("TAG_MANAGER_UI_TEST","1")
    monkeypatch.setenv("TAG_MANAGER_PROFILE_NAVIGATION","1")
    from threading import Event
    from PySide6.QtCore import Signal
    from PySide6.QtWidgets import QApplication,QWidget
    import qt_app.main_window as module

    started=Event(); release=Event(); captured={}
    def prepare(state,job):
        started.set(); job.update(1,2,"Preparing synthetic System Knowledge")
        if not release.wait(5):raise TimeoutError("Synthetic preparation was not released")
        job.update(2,2,"Synthetic System Knowledge ready")
        return SimpleNamespace(
            tags=state.knowledge,is_current=lambda current:current is state,
        )

    class FastKnowledgePage(QWidget):
        data_changed=Signal(); scoped_data_changed=Signal(object); find_new_knowledge_requested=Signal()
        review_meaning_proposals_requested=Signal(str)
        review_broader_proposals_requested=Signal(str)
        maintenance_applied=Signal(); show_dataset_tag=Signal(str)
        edit_image_data=Signal(str); force_ai_requested=Signal(object,str)
        content_ratings_requested=Signal(object)
        content_sensitivity_changed=Signal(object)
        open_automation=Signal(str,object); open_dataset=Signal(str,object)
        downstream_updates_changed=Signal(); knowledge_pack_import_requested=Signal()

        def __init__(self,state,*,ui_settings=None,preparation=None):
            super().__init__(); captured.update(
                state=state,ui_settings=ui_settings,preparation=preparation,
            ); self.refreshes=0

        def refresh_visible_gallery_statuses(self):self.refreshes+=1
        def confirm_discard_order_changes(self):return True
        def has_active_background_work(self):return False
        def request_background_shutdown(self):captured['shutdown']=True

    monkeypatch.setattr(module,"prepare_knowledge_page",prepare)
    monkeypatch.setattr(module,"KnowledgePage",FastKnowledgePage)
    app=QApplication.instance() or QApplication([])
    window=module.TagManagerWindow(genuinely_new_profile=False)
    try:
        began=time.perf_counter(); window.navigation.setCurrentRow(4)
        assert time.perf_counter()-began<0.2
        assert window.stack.currentIndex()==4 and not hasattr(window,"knowledge_page")
        assert started.wait(2)
        release.set()
        deadline=time.perf_counter()+3
        while (
            not hasattr(window,"knowledge_page")
            or window.knowledge_page.refreshes<1
        ) and time.perf_counter()<deadline:
            app.processEvents(); time.sleep(0.01)
        assert hasattr(window,"knowledge_page")
        assert captured["preparation"].tags is window.state.knowledge
        assert window.knowledge_page.refreshes==1
        assert window._knowledge_page_task is None
    finally:
        release.set(); window.close(); window.state.jobs.shutdown(wait=True)
        app.processEvents()
    assert captured['shutdown']


def test_multi_selection_never_edits_or_stages_an_unselected_current_row(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtCore import QItemSelectionModel
    from PySide6.QtWidgets import QApplication
    from core import TagDatabase

    app=QApplication.instance() or QApplication([]); page,tag_path,module=_knowledge_page(monkeypatch,tmp_path,tag_count=3); page.show(); app.processEvents()
    try:
        ids=[page.tag_model.stable_id(page.tag_model.index(row,0)) for row in range(3)]
        selected_ids=(ids[0],ids[2]); middle_id=ids[1]; selection=page.tag_list.selectionModel(); selection.clearSelection()
        for stable_id in selected_ids:selection.select(page.tag_model.index_for_id(stable_id),QItemSelectionModel.Select|QItemSelectionModel.Rows)
        selection.setCurrentIndex(page.tag_model.index_for_id(middle_id),QItemSelectionModel.NoUpdate); page._tag_selection_changed(); app.processEvents()
        assert page.tag_model.stable_id(page.tag_list.currentIndex()) in selected_ids
        assert not page.tag_editor_tabs.isEnabled()

        before={stable_id:record.category for stable_id,record in TagDatabase(tag_path).tags.items()}
        target=page.categories.find_id_by_label("Composition"); assert target
        monkeypatch.setattr(page,"_choose_tag_category_change",lambda records:target)
        page.change_selected_tag_categories(); app.processEvents()
        staged=page.category_workspace.session._state.tags
        assert all(staged[stable_id].category==target for stable_id in selected_ids)
        assert staged[middle_id].category==before[middle_id]
        assert TagDatabase(tag_path).tags[middle_id].category==before[middle_id]

        page.category_workspace.discard_staged_changes()
        page.current_tag_id=middle_id; page._tag_save_pending=True
        messages=[]; monkeypatch.setattr(module.QMessageBox,"information",lambda *args:messages.append(args[2]))
        page.change_selected_tag_categories()
        assert messages and "did not stage or save anything" in messages[0]
        assert not page.category_workspace.has_unsaved_changes()
        assert TagDatabase(tag_path).tags[middle_id].category==before[middle_id]
    finally:
        page._tag_save_pending=False; page.close(); app.processEvents()


def test_categories_and_tags_share_one_searchable_category_canvas(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtCore import QRect,QSize,Qt
    from PySide6.QtWidgets import QApplication,QScrollArea

    app=QApplication.instance() or QApplication([]); page,_,module=_knowledge_page(monkeypatch,tmp_path,tag_count=5); page.show(); app.processEvents()
    try:
        assert page.header.title.text()=="Tag Encyclopedia"
        assert not hasattr(page,"tabs") and page.workbench is page.category_scope_page.parentWidget()
        assert not any(
            hasattr(page,name)
            for name in ("people_kind","people_search","people_list","person_name","person_series")
        )
        assert not hasattr(page,"knowledge_scope") and not hasattr(page,"knowledge_stack")
        assert page.category_workspace.search.isHidden() and page._workbench_scope()=="categories"
        assert page.category_workspace.move_button.isHidden()
        assert page.category_workspace.actions_button.isHidden()
        assert page.knowledge_history_button.isVisible()
        assert page.knowledge_new_button.isVisible()
        assert page.knowledge_more_button.isVisible()
        assert page.knowledge_more_button.text()=="Knowledge Actions"
        assert page.knowledge_back_button.isHidden() and page.knowledge_forward_button.isHidden()
        assert page.category_workspace.initial_actions.isVisible()
        assert page.category_workspace.add_tag_button.isHidden()
        assert page.category_workspace.context_actions_button.isHidden()
        page.category_workspace.restore_navigation_context(("category","image"))
        app.processEvents()
        assert page.category_workspace.add_tag_button.isVisible()
        assert page.category_workspace.context_actions_button.isVisible()
        assert page.category_workspace.edit_tag_button.isHidden()
        assert page.category_workspace.change_tag_category_button.isHidden()
        assert page.category_workspace.arrange_caption_button.isHidden()
        assert page.category_workspace.review_show_all_button.isHidden()
        page.category_workspace._populate_actions_menu()
        menu_labels={action.text() for action in page.category_workspace.actions_menu.actions()}
        assert "Edit Selected Tag…" in menu_labels
        assert "Arrange Caption Order…" in menu_labels
        stable_id=page.tags.find("workbench tag 0002").id
        page.knowledge_search.setText("workbench tag 0002")
        from PySide6.QtTest import QTest
        QTest.qWait(220); app.processEvents()
        assert page.knowledge_search.text()=="workbench tag 0002" and page.category_workspace.search.text()=="workbench tag 0002"
        assert "1 matching SDXL Tag" in page.category_workspace.status.text()
        opened=[]
        def close_editor(dialog):
            dialog.show()
            for _ in range(4):app.processEvents()
            opened.append(dialog.windowTitle())
            scroll=dialog.findChild(QScrollArea,"tagDetailsScroll")
            assert scroll is not None and scroll.widget() is page.tag_editor_panel
            page._set_tag_save_status(
                "Not saved — choose an existing category.",error=True,
            )
            sticky=page.tag_save_status
            assert page._tag_dialog_status is sticky
            assert not sticky.isHidden()
            assert sticky.text()=="Not saved — choose an existing category."
            assert dialog.size()==module._bounded_tag_editor_size(dialog.screen().availableGeometry())
            dialog.reject()
            return module.QDialog.Rejected
        monkeypatch.setattr(module.QDialog,"exec",close_editor)
        page.knowledge_search.returnPressed.emit(); app.processEvents()
        assert page.current_tag_id==stable_id and opened==["Edit SDXL Tag — workbench tag 0002"]
        assert page.tag_editor_panel.parent() is page.tag_splitter
        assert page.tag_appearance_editor.allowed_scopes==("tag",)
        assert page.tag_appearance_editor.scope.findData("category")==-1
        assert page.tag_appearance_editor.scope.findData("rules")==-1
        assert not page.tag_appearance_editor.manage_global_button.isHidden()
        assert module._bounded_tag_editor_size(QRect(0,0,1920,1040))==QSize(980,650)
        assert module._bounded_tag_editor_size(QRect(0,0,1280,720))==QSize(980,624)
        assert page.knowledge_staged_status.text()=="Category edits save automatically · Tag Details uses Save Tag"
        assert not hasattr(page,"knowledge_review_staged")
        assert page._workbench_scope()=="categories" and page.category_workspace.views.count()==1
        page._populate_knowledge_more_menu()
        find_new=next(
            action for action in page.knowledge_more_menu.actions()
            if action.text()=="Find New Knowledge…"
        )
        discovery_requests=[]
        page.find_new_knowledge_requested.connect(
            lambda:discovery_requests.append(True)
        )
        find_new.trigger()
        assert discovery_requests==[True]
        assert "does not reread TXT or Metadata" in find_new.toolTip()
        counts=page.local_discovery_review_counts()
        assert set(counts)=={"needs_organization","missing_relationships"}
        assert all(isinstance(value,int) for value in counts.values())
        pending_messages=[]
        monkeypatch.setattr(page,"_flush_tag_save",lambda:None)
        monkeypatch.setattr(
            module.QMessageBox,"information",
            lambda _parent,_title,message:pending_messages.append(message),
        )
        page._tag_save_pending=True
        find_new.trigger()
        assert discovery_requests==[True]
        assert pending_messages and "saved authority" in pending_messages[-1]
        page._tag_save_pending=False
        assert any(
            action.text()=="Restore Shipped Values…"
            for action in page.knowledge_more_menu.actions()
        )
        has_promotion_action=any(
            action.text()=="Propose Local Changes as Future Defaults…"
            for action in page.knowledge_more_menu.actions()
        )
        assert has_promotion_action==Path(
            module.__file__
        ).with_name("knowledge_promotion_dialog.py").is_file()
        assert any(
            action.text()=="Review Removed Vocabulary…"
            for action in page.knowledge_more_menu.actions()
        )
        assert any(action.text()=="Manage Tag Colors…" for action in page.knowledge_more_menu.actions())
        next(
            action for action in page.knowledge_more_menu.actions()
            if action.text()=="Review Safe Fixes…"
        ).trigger()
        assert page.workspace_stack.currentWidget() is page.system_knowledge_maintenance
        scope=page.system_knowledge_maintenance._handoff_scope
        assert scope["kind"]=="system_knowledge"
        assert scope["origin"]=="tag_encyclopedia"
        assert scope["selected_kind"]=="category" and scope["selected_id"]
        assert "did not run a job" in page.system_knowledge_maintenance.status.text()
    finally:
        page.close(); app.processEvents()


def test_tag_encyclopedia_related_search_is_explicit_and_tag_summary_only_shows_exact_exceptions(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from core.consumer_policies import (
        EXACT_TAG,SEARCH_ORGANIZATION,ConsumerPolicyRecord,
        consumer_policy_record_id,
    )
    from core.consumer_policy_search import ConsumerPolicySearchService
    from core.knowledge_relationships import (
        SPECIFICITY,KnowledgeRelationship,RelationshipEndpoint,
    )

    app=QApplication.instance() or QApplication([])
    page,_,module=_knowledge_page(monkeypatch,tmp_path,tag_count=5)
    page.show(); app.processEvents()
    try:
        specific=page.tags.find("workbench tag 0000")
        broader=page.tags.find("workbench tag 0002")
        relationship=KnowledgeRelationship(
            "test.search.specificity",SPECIFICITY,(
                RelationshipEndpoint("tag",specific.id,specific.display),
                RelationshipEndpoint("tag",broader.id,broader.display),
            ),directed=True,scope="organization",reviewed=True,
            source="test",layer="user",
        )
        module.RELATIONSHIPS_PATH.parent.mkdir(parents=True,exist_ok=True)
        module.RELATIONSHIPS_PATH.write_text(json.dumps({
            "schema_version":1,"relationships":[relationship.to_dict()],
        }),encoding="utf-8")
        page._policy_search_service=ConsumerPolicySearchService.from_paths(
            page.tags,
            default_relationships=module.DEFAULTS_DIR/"relationships.json",
            user_relationships=module.RELATIONSHIPS_PATH,
            default_policies=module.DEFAULTS_DIR/"consumer_policies.json",
            user_policies=module.CONSUMER_POLICIES_PATH,
        )

        page.knowledge_search.setText(specific.display); app.processEvents()
        assert not page.knowledge_related_results.isVisible()
        assert not page.category_workspace._policy_search_tag_ids

        page.knowledge_related_search.setChecked(True); app.processEvents()
        assert page.knowledge_related_results.topLevelItemCount()==1
        item=page.knowledge_related_results.topLevelItem(0)
        assert item.text(0)==broader.display
        assert "Broader" in item.text(1) and "organization" in item.text(1)
        assert "Discover Related" in item.text(2)
        assert "test.search.specificity" in item.toolTip(0)
        assert page.category_workspace._policy_search_tag_ids=={broader.id}
        assert page._capture_navigation_context().include_related

        page.show_tag(page.tag_model.index_for_id(specific.id)); app.processEvents()
        assert page.tag_consumer_restriction.isHidden()
        policy=ConsumerPolicyRecord(
            consumer_policy_record_id(EXACT_TAG,specific.id,SEARCH_ORGANIZATION),
            EXACT_TAG,specific.id,SEARCH_ORGANIZATION,"canonicalize_identity",
            "Reviewed exact test restriction.",layer="user",reviewed=True,
        )
        module.CONSUMER_POLICIES_PATH.parent.mkdir(parents=True,exist_ok=True)
        module.CONSUMER_POLICIES_PATH.write_text(json.dumps({
            "schema_version":1,"layer":"user","policies":[policy.to_dict()],
        }),encoding="utf-8")
        page._consumer_policy_resolver=None; page._consumer_policy_error=""
        page._load_tag_record_into_editor(specific,load_examples=False)
        assert not page.tag_consumer_restriction.isHidden()
        assert "Exact reviewed consumer exception" in page.tag_consumer_restriction.text()
        assert "consumer-policy.tag" in page.tag_consumer_restriction.toolTip()
        assert page.tag_meaning_group.isAncestorOf(page.tag_notes)
    finally:
        page._tag_save_pending=False; page.close(); app.processEvents()


def test_system_knowledge_return_handoff_restores_selected_context(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication

    app=QApplication.instance() or QApplication([])
    page,_,_=_knowledge_page(monkeypatch,tmp_path,tag_count=4)
    page.show(); app.processEvents()
    try:
        tag_id=page.tags.find("workbench tag 0002").id
        category_id=page.tags.tags[tag_id].category
        page.knowledge_search.setText("workbench")
        page.open_review_view("all")
        page.category_workspace.restore_navigation_context(
            ("category",category_id),(tag_id,)
        )
        page.knowledge_related_search.setChecked(True)
        original=page._maintenance_scope()
        assert original["include_related"] is True
        assert page.open_function(
            "knowledge.system_knowledge.safe_fixes",original,
        )
        assert page.workspace_stack.currentWidget() is page.system_knowledge_maintenance
        page._return_from_system_knowledge_maintenance()
        assert page.workspace_stack.currentWidget() is page.workbench
        restored=page._capture_navigation_context()
        assert restored.query=="workbench"
        assert restored.review_view_id=="all"
        assert restored.include_related is True
        assert page.knowledge_related_search.isChecked()
        assert restored.selected_kind=="category"
        assert restored.selected_id==category_id
        assert restored.membership_tag_ids==(tag_id,)
    finally:
        page.close(); app.processEvents()


def test_system_knowledge_maintenance_waits_for_category_workspace_save(
    monkeypatch,tmp_path,
):
    from unittest.mock import Mock

    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication

    app=QApplication.instance() or QApplication([])
    page,_,module=_knowledge_page(monkeypatch,tmp_path,tag_count=3)
    try:
        monkeypatch.setattr(
            page.category_workspace,"has_unsaved_changes",lambda:True,
        )
        information=Mock()
        monkeypatch.setattr(module.QMessageBox,"information",information)

        assert not page.open_function(
            "knowledge.system_knowledge.safe_fixes",{"origin":"test"},
        )
        assert page.workspace_stack.currentWidget() is page.workbench
        assert information.call_count==1

        maintenance=page.system_knowledge_maintenance
        page.state.begin_long_operation=Mock(return_value=(True,None))
        maintenance._apply_safe_fixes({"synthetic_tag"},set())
        assert "Category Workspace save" in maintenance.status.text()
        page.state.begin_long_operation.assert_not_called()
    finally:
        page.close(); app.processEvents()


def test_system_knowledge_maintenance_locks_navigation_and_drains_shutdown(
    monkeypatch,tmp_path,
):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication

    class DeferredPool:
        def __init__(self):self.tasks=[]
        def start(self,task):self.tasks.append(task)

    app=QApplication.instance() or QApplication([])
    page,_,_module=_knowledge_page(monkeypatch,tmp_path,tag_count=3)
    try:
        maintenance=page.system_knowledge_maintenance
        pool=DeferredPool(); maintenance.pool=pool
        monkeypatch.setattr(
            _module.QMessageBox,"information",lambda *_args:None,
        )
        assert page.open_function(
            "knowledge.system_knowledge.safe_fixes",{"origin":"test"},
        )
        maintenance.scan_system_knowledge()

        assert maintenance.has_active_background_work()
        assert not page.open_function(
            "knowledge.system_knowledge.safe_fixes",{"origin":"second_handoff"},
        )
        assert not maintenance.return_button.isEnabled()
        assert not maintenance.review_button.isEnabled()
        assert all(not button.isEnabled() for button in maintenance.review_view_buttons)
        assert maintenance.request_background_shutdown()
        finished=[]
        maintenance.background_work_finished.connect(lambda:finished.append(True))

        pool.tasks.pop().run(); app.processEvents()

        assert not maintenance.has_active_background_work()
        assert finished==[True]
        assert page.workspace_stack.currentWidget() is maintenance
    finally:
        page.close(); app.processEvents()


def test_system_knowledge_stale_apply_requires_a_fresh_scan(
    monkeypatch,tmp_path,
):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from core import TagDatabase

    app=QApplication.instance() or QApplication([])
    page,tag_path,_module=_knowledge_page(monkeypatch,tmp_path,tag_count=3)
    try:
        record=next(iter(page.tags.tags.values()))
        record.display="black shirt"; record.category="uncategorized"
        page.tags._rebuild_lookup(); page.tags.save()
        maintenance=page.system_knowledge_maintenance
        assert page.open_function(
            "knowledge.system_knowledge.safe_fixes",{"origin":"test"},
        )
        maintenance.scan_system_knowledge(); app.processEvents()
        assert maintenance._report is not None

        external=TagDatabase(tag_path)
        external.add_known_tag("external concurrent edit",category="objects")
        external.save()
        maintenance._apply_safe_fixes({record.id},set()); app.processEvents()

        current=TagDatabase(tag_path)
        assert current.find("external concurrent edit") is not None
        assert current.tags[record.id].category=="uncategorized"
        assert maintenance._report is None
        assert maintenance.report_tree.topLevelItemCount()==0
        assert "no longer current" in maintenance.status.text()
        assert not (tag_path.parent/"backups"/"system-knowledge-curation").exists()
    finally:
        page.close(); app.processEvents()


def test_system_knowledge_apply_finishes_verified_write_before_shutdown(
    monkeypatch,tmp_path,
):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from core import TagDatabase

    class DeferredPool:
        def __init__(self):self.tasks=[]
        def start(self,task):self.tasks.append(task)

    app=QApplication.instance() or QApplication([])
    page,tag_path,_module=_knowledge_page(monkeypatch,tmp_path,tag_count=3)
    try:
        record=next(iter(page.tags.tags.values()))
        record.display="black shirt"; record.category="uncategorized"
        page.tags._rebuild_lookup(); page.tags.save()
        maintenance=page.system_knowledge_maintenance
        assert page.open_function(
            "knowledge.system_knowledge.safe_fixes",{"origin":"test"},
        )
        maintenance.scan_system_knowledge(); app.processEvents()
        assert maintenance._report is not None

        pool=DeferredPool(); maintenance.pool=pool
        published=[]; finished=[]
        maintenance.knowledge_changed.connect(lambda:published.append(True))
        maintenance.background_work_finished.connect(lambda:finished.append(True))
        maintenance._apply_safe_fixes({record.id},set())
        assert maintenance.request_background_shutdown()

        pool.tasks.pop().run(); app.processEvents()

        assert TagDatabase(tag_path).tags[record.id].category=="clothing_tops"
        assert not published
        assert finished==[True]
        assert not maintenance.has_active_background_work()
    finally:
        page.close(); app.processEvents()


def test_system_knowledge_review_shortcut_restores_related_mode_and_workbench(
    monkeypatch,tmp_path,
):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication

    app=QApplication.instance() or QApplication([])
    page,_,_module=_knowledge_page(monkeypatch,tmp_path,tag_count=3)
    try:
        page.knowledge_related_search.setChecked(True)
        scope=page._maintenance_scope()
        assert page.open_function(
            "knowledge.system_knowledge.safe_fixes",scope,
        )
        page.system_knowledge_maintenance._open_review("sensitivity")
        app.processEvents()

        assert page.workspace_stack.currentWidget() is page.workbench
        assert page.knowledge_related_search.isChecked()
        assert page.knowledge_review_view.currentData()=="sensitivity"
    finally:
        page.close(); app.processEvents()


def test_system_knowledge_failed_rescan_discards_previous_report(
    monkeypatch,tmp_path,
):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication

    app=QApplication.instance() or QApplication([])
    page,_,module=_knowledge_page(monkeypatch,tmp_path,tag_count=3)
    try:
        maintenance=page.system_knowledge_maintenance
        assert page.open_function(
            "knowledge.system_knowledge.safe_fixes",{"origin":"test"},
        )
        maintenance.scan_system_knowledge(); app.processEvents()
        assert maintenance._report is not None
        critical=[]
        monkeypatch.setattr(
            module.QMessageBox,"critical",lambda *args:critical.append(args),
        )

        def fail_scan():
            raise OSError("synthetic scan failure")

        monkeypatch.setattr(maintenance,"_scan_work",fail_scan)
        maintenance.scan_system_knowledge(); app.processEvents()

        assert critical
        assert maintenance._report is None
        assert maintenance.report_tree.topLevelItemCount()==0
        assert "previous report was discarded" in maintenance.status.text()
    finally:
        page.close(); app.processEvents()


def test_tag_details_category_search_and_relationship_groups_are_explicit(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication,QGroupBox,QLabel,QSizePolicy

    app=QApplication.instance() or QApplication([]); page,_,_=_knowledge_page(monkeypatch,tmp_path,tag_count=3); page.show(); app.processEvents()
    try:
        record=page.tags.find("workbench tag 0000"); page.show_tag(page.tag_model.index_for_id(record.id))
        assert page.tag_category.maxVisibleItems()==12
        assert page.tag_category.completer().filterMode()==Qt.MatchContains
        original=page.tag_category.currentData()
        page.tag_category.lineEdit().setText("not a real category"); page.tag_category.lineEdit().editingFinished.emit(); app.processEvents()
        assert page.tag_category.currentData()==original
        summary_groups={group.title() for group in page.tag_editor_tabs.widget(0).findChildren(QGroupBox)}
        relationship_groups={group.title() for group in page.tag_editor_tabs.widget(1).findChildren(QGroupBox)}
        assert "Meaning && Usage" in summary_groups  # Qt renders the literal ampersand.
        assert "Meaning && Usage" not in relationship_groups
        assert "Notes" not in relationship_groups
        assert {"Names and aliases","How this tag is derived","Reusable variations","Semantic links"}<=relationship_groups
        assert page.tag_notes.accessibleName()=="Meaning and Usage notes"
        assert page.tag_meaning_group.isAncestorOf(page.tag_notes)
        assert isinstance(page.tag_pattern_preview,QLabel)
        assert not hasattr(page,"tag_reuse_details_button")
        assert page.tag_effective_base_card.accessibleName()=="Effective Base SDXL Tag"
        assert not page.tag_reuse_group.isHidden()
        assert "No reusable modifier policy" in page.tag_reuse_summary.text()
        assert not page.tag_allowed_modifier_editor.isHidden()
        assert page.tag_basics_form_host.sizePolicy().verticalPolicy()==QSizePolicy.Maximum
        assert page.tag_basics_tab.layout().stretch(
            page.tag_basics_tab.layout().indexOf(page.tag_basics_form_host)
        )==0
        assert page.tag_basics_tab.layout().stretch(
            page.tag_basics_tab.layout().count()-1
        )==1
        assert page.tag_editor_tabs.minimumSizeHint().height()<=sum((
            page.tag_basics_tab.minimumSizeHint().height(),
            page.tag_editor_tabs.tabBar().minimumSizeHint().height(),8,
        ))
        assert page.tag_gallery.maximumHeight()==430
        assert page.tag_gallery.sizePolicy().verticalPolicy()==QSizePolicy.Maximum
    finally:
        page._tag_save_pending=False; page.close(); app.processEvents()


def test_modifier_values_explain_missing_policy_and_require_an_explicit_choice(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication,QLabel,QPushButton
    from core import TagDatabase

    app=QApplication.instance() or QApplication([]); page,tag_path,_=_knowledge_page(monkeypatch,tmp_path,tag_count=3); page.show(); app.processEvents()
    try:
        colored=page.tags.find("workbench tag 0000"); base=page.tags.find("workbench tag 0001"); specialized=page.tags.find("workbench tag 0002")
        blue=page.tags.add_known_tag("blue",category="modifier_color")
        colored.display="colored sclera"; colored.category="appearance_eyes"; colored.parent_id=None; colored.concept_id=None; colored.attributes=[]
        base.display="sclera"; base.category="appearance_eyes"; base.parent_id=None; base.concept_id="eyes"; base.attributes=[]; base.allowed_modifier_groups=["modifier_color","size","state"]
        specialized.display="blue sclera"; specialized.category="appearance_eyes"; specialized.parent_id=base.id; specialized.concept_id=None; specialized.attributes=[]
        page.tags._rebuild_lookup(); page.tags.save(); _review_all_values(page,base,"modifier_color","size","state"); page._tag_view_cache=None

        page._load_tag_record_into_editor(colored); app.processEvents()
        assert page.tag_attributes.slot_host.isHidden()
        assert "Choose a Base Tag above" in page.tag_attributes.status.text()
        assert "Possible base" in page.tag_attributes.status.text()
        assert "sclera" in page.tag_attributes.status.text()
        assert "No composition is resolved" in page.tag_composition_preview.text()
        assert page.tag_pattern_preview.isHidden()
        assert "No reusable modifier policy" in page.tag_reuse_summary.text()

        page._load_tag_record_into_editor(specialized); app.processEvents()
        assert not page.tag_reuse_group.isHidden()
        assert page.tag_reuse_summary.text().startswith("This tag can be specialized by Color")
        assert page.tag_effective_base.values()==(base.id,)
        assert page.tag_base_effective.text()=="Explicit override"
        color_slot=page.tag_attributes.slot_box("modifier_color")
        assert color_slot is not None and color_slot.currentData()==""
        assert color_slot.lineEdit().placeholderText()=="Search reviewed color values…"
        assert "Color" in page.tag_reuse_summary.text()
        assert not page.tag_pattern_preview.isHidden()
        assert page.tag_pattern_preview.text().startswith("Value scopes — Color: all values")
        assert "[{" not in page.tag_pattern_preview.text()
        assert any(
            "Suggested: blue" in label.text()
            for label in page.tag_attributes.findChildren(QLabel)
        )
        suggestion_button=next(
            button for button in page.tag_attributes.findChildren(QPushButton)
            if button.text()=="Use Suggested"
        )
        dependency_events=[]
        page.state.events.subscribe(
            "knowledge_changed",lambda **payload:dependency_events.append(payload),
        )
        suggestion_button.click(); app.processEvents()
        assert page.tag_attributes.values()==(blue.id,)
        from core.modifier_composition import modifier_composition_resolutions
        from core.relationship_store import RelationshipStore
        saved=TagDatabase(tag_path).tags[specialized.id]
        assert saved.attributes==[]
        relationships=RelationshipStore(tmp_path/"user"/"relationships.json")
        decision=modifier_composition_resolutions(
            relationships.relationships.values(),tags=page.tags,
            categories=page.categories,foundation=page.foundation,
            modifier_roles=page._modifier_roles,
        )[specialized.id]["modifier_color"]
        assert decision.operation=="exact_name_suggestion"
        assert decision.value_id==blue.id
        assert page.tag_composition_preview.text()=="Color: blue + Base: sclera → blue sclera"
        assert dependency_events and dependency_events[-1]["complete"] is True
        assert dependency_events[-1]["dependency_kind"]=="relationship"
        assert set(dependency_events[-1]["tag_ids"])=={
            specialized.id,base.id,blue.id,
        }
        assert dependency_events[-1]["relationship_ids"]==(
            decision.relationship_id,
        )

        page._reload_modifier_roles()
        current=page._modifier_policy_service.effective_for_tag(base.id)
        page._modifier_policy_service.apply({base.id:None},expected_fingerprints={base.id:current.record_fingerprint})
        page._reload_modifier_roles(); page._load_tag_record_into_editor(page.tags.tags[specialized.id]); app.processEvents()
        assert page.tag_attributes.values()==(blue.id,)
        assert page.tag_attributes.slot_host.isHidden()
        assert "no reviewed modifier policy" in page.tag_attributes.status.text()
        assert "blue" in page.tag_attributes.preserved_notice.text()
        assert not page.tag_attributes.findChildren(QPushButton)
    finally:
        page._tag_save_pending=False; page.close(); app.processEvents()


def test_modifier_slots_resolve_single_value_conflicts_and_preserve_future_values(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication,QPushButton
    from core import TagDatabase

    app=QApplication.instance() or QApplication([])
    page,tag_path,_=_knowledge_page(monkeypatch,tmp_path,tag_count=2)
    page.show(); app.processEvents()
    try:
        base=page.tags.find("workbench tag 0000")
        composed=page.tags.find("workbench tag 0001")
        blue=page.tags.add_known_tag("blue",category="modifier_color")
        red=page.tags.add_known_tag("red",category="modifier_color")
        alternate=page.tags.add_known_tag("fabric",category="clothing_tops")
        base.display="hoodie"; base.category="clothing_tops"
        base.allowed_modifier_groups=["modifier_color"]
        alternate.allowed_modifier_groups=[]
        composed.display="red hoodie"; composed.category="clothing_tops"
        composed.parent_id=base.id
        composed.attributes=[blue.id,red.id,"future_finish:matte"]
        page.tags._rebuild_lookup(); page.tags.save(); _review_all_values(page,base,"modifier_color")

        page._load_tag_record_into_editor(composed); app.processEvents()
        color_slot=page.tag_attributes.slot_box("modifier_color")
        assert color_slot is not None
        assert color_slot.currentData()==page.tag_attributes.REVIEW_VALUE
        assert page.tag_attributes.conflict_groups()==("modifier_color",)
        assert page.tag_attributes.preserved_values()==("future_finish:matte",)
        assert color_slot.maxVisibleItems()==12
        assert color_slot.accessibleName()=="Color modifier slot"
        assert "Not set" in [color_slot.itemText(index) for index in range(color_slot.count())]
        assert page.tag_composition_preview.text().startswith("Review required —")
        assert not any(
            button.text()=="Keep Current"
            for button in page.tag_attributes.findChildren(QPushButton)
        )

        color_slot.setCurrentIndex(color_slot.findData(red.id)); app.processEvents()

        from core.modifier_composition import modifier_composition_resolutions
        from core.relationship_store import RelationshipStore
        saved=TagDatabase(tag_path).tags[composed.id]
        assert saved.attributes==["future_finish:matte"]
        relationships=RelationshipStore(tmp_path/"user"/"relationships.json")
        decision=modifier_composition_resolutions(
            relationships.relationships.values(),tags=page.tags,
            categories=page.categories,foundation=page.foundation,
            modifier_roles=page._modifier_roles,
        )[composed.id]["modifier_color"]
        assert decision.operation=="manual_choice"
        assert decision.value_id==red.id
        assert page.tag_attributes.conflict_groups()==()
        assert page.tag_attributes.preserved_values()==("future_finish:matte",)
        assert page.tag_composition_preview.text().startswith(
            "Color: red + Base: hoodie → red hoodie"
        )
        assert "remain unresolved" in page.tag_composition_preview.text()

        assert page.tag_parent._apply((alternate.id,)); app.processEvents()
        moved=TagDatabase(tag_path).tags[composed.id]
        assert moved.parent_id is None
        from core.tag_semantic_relationships import effective_tag_semantic_links
        assert effective_tag_semantic_links(
            moved,
            RelationshipStore(
                tmp_path/"user"/"relationships.json"
            ).relationships.values(),
        ).parent_id==alternate.id
        assert moved.attributes==["future_finish:matte"]
        assert page.tag_attributes.slot_host.isHidden()
        assert "no reviewed modifier policy" in page.tag_attributes.status.text()
        assert "red" in page.tag_attributes.preserved_notice.text()
    finally:
        page._tag_save_pending=False; page.close(); app.processEvents()


def test_modifier_suggestion_rejection_is_saved_and_name_scoped(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication,QPushButton
    from core import TagDatabase

    app=QApplication.instance() or QApplication([])
    page,tag_path,_=_knowledge_page(monkeypatch,tmp_path,tag_count=2)
    page.show(); app.processEvents()
    try:
        base=page.tags.find("workbench tag 0000")
        composed=page.tags.find("workbench tag 0001")
        blue=page.tags.add_known_tag("blue",category="modifier_color")
        blue.aliases=["azure"]
        base.display="sclera"; base.category="appearance_eyes"; base.concept_id="eyes"; base.allowed_modifier_groups=["modifier_color"]
        composed.display="blue sclera"; composed.category="appearance_eyes"
        composed.parent_id=base.id; composed.attributes=[]
        page.tags._rebuild_lookup(); page.tags.save(); _review_all_values(page,base,"modifier_color")

        page._load_tag_record_into_editor(composed); app.processEvents()
        dismiss=next(
            button for button in page.tag_attributes.findChildren(QPushButton)
            if button.text()=="Dismiss"
        )
        dismiss.click(); app.processEvents()

        from core.modifier_composition import modifier_composition_resolutions
        from core.relationship_store import RelationshipStore
        saved=TagDatabase(tag_path).tags[composed.id]
        relationships=RelationshipStore(tmp_path/"user"/"relationships.json")
        decision=modifier_composition_resolutions(
            relationships.relationships.values(),tags=page.tags,
            categories=page.categories,foundation=page.foundation,
            modifier_roles=page._modifier_roles,
        )[composed.id]["modifier_color"]
        assert saved.attributes==[]
        assert decision.operation=="reject_exact_name_suggestion"
        assert decision.suggested_value_id==blue.id
        assert decision.tag_name=="blue sclera"
        assert not any(
            button.text()=="Use Suggested"
            for button in page.tag_attributes.findChildren(QPushButton)
        )

        page._load_tag_record_into_editor(page.tags.tags[composed.id]); app.processEvents()
        assert not any(
            button.text()=="Use Suggested"
            for button in page.tag_attributes.findChildren(QPushButton)
        )
        monkeypatch.setattr(page,"_offer_rename_image_update",lambda *_args,**_kwargs:None)
        monkeypatch.setattr(page,"_confirm_alias_additions",lambda *_args,**_kwargs:True)
        page.tag_name.setText("azure sclera")
        page.tag_name.textEdited.emit("azure sclera")
        page.tag_name.editingFinished.emit(); app.processEvents()
        assert any(
            button.text()=="Use Suggested"
            for button in page.tag_attributes.findChildren(QPushButton)
        )
    finally:
        page._tag_save_pending=False; page.close(); app.processEvents()


def test_reusable_modifier_policy_is_editable_from_base_value_and_composed_tags(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from core import TagDatabase

    app=QApplication.instance() or QApplication([])
    page,tag_path,_=_knowledge_page(monkeypatch,tmp_path,tag_count=3)
    page.show(); app.processEvents()
    try:
        hoodie=page.tags.add_known_tag("hoodie",category="clothing_tops")
        blue=page.tags.add_known_tag("blue",category="modifier_color")
        blue_hoodie=page.tags.add_known_tag("blue hoodie",category="clothing_tops")
        blue_hoodie.parent_id=hoodie.id; blue_hoodie.attributes=[blue.id]
        page.tags.save()

        page._load_tag_record_into_editor(hoodie); app.processEvents()
        assert page.tag_allowed_modifier_editor.values()==(
            "modifier_color","modifier_material","modifier_pattern","size","state",
        )
        assert "Reviewed foundation default for hoodie" in page.tag_reuse_source.text()
        assert not page.tag_reuse_policy_host.isHidden()

        page._tag_reuse_policy_changed(("color","material")); app.processEvents()
        saved=TagDatabase(tag_path).tags[hoodie.id]
        assert saved.allowed_modifier_groups is None,page.tag_save_status.text()
        assert "Explicit reviewed relationship policy" in page.tag_reuse_source.text()
        assert not page.tag_reuse_inherit.isHidden()
        from core.knowledge_relationships import ALLOWED_DIMENSION
        from core.relationship_store import RelationshipStore
        policies=tuple(
            relationship
            for relationship in RelationshipStore(
                tmp_path/"user"/"relationships.json"
            ).relationships.values()
            if relationship.kind==ALLOWED_DIMENSION
            and relationship.source_endpoint.id==hoodie.id
            and not relationship.disabled
        )
        assert {
            relationship.target_endpoints[0].id for relationship in policies
        }=={"modifier_color","modifier_material"}

        monkeypatch.setattr(
            page.foundation,"modifier_policy_base_entries",
            lambda *_args,**_kwargs:(_ for _ in ()).throw(AssertionError("modifier compatibility inventory must not run while Tag Details opens")),
        )
        page._load_tag_record_into_editor(blue); app.processEvents()
        assert "Color modifier value" in page.tag_reuse_summary.text()
        assert "loaded only when" in page.tag_reuse_summary.text()
        assert not page.tag_modifier_compatibility_host.isHidden()
        assert page.tag_modifier_compatibility_button.isEnabled()

        assert page._apply_modifier_compatibility_request(
            blue.id,"color",(hoodie.id,),(),
        )
        app.processEvents()
        saved=TagDatabase(tag_path).tags[hoodie.id]
        assert saved.allowed_modifier_groups is None
        assert "allowed_modifier_groups_provenance" not in saved.relation_extras
        policy_records=tuple(
            relationship
            for relationship in RelationshipStore(
                tmp_path/"user"/"relationships.json"
            ).relationships.values()
            if relationship.kind==ALLOWED_DIMENSION
            and relationship.source_endpoint.id==hoodie.id
        )
        assert {
            dict(relationship.details)["review_source"]
            for relationship in policy_records
        }=={"qt_modifier_compatibility_workspace"}
        assert {
            dict(relationship.details)["operation"]
            for relationship in policy_records
        }=={"remove"}

        assert page._apply_modifier_compatibility_request(
            blue.id,"color",(),(hoodie.id,),
        )
        app.processEvents()
        saved=TagDatabase(tag_path).tags[hoodie.id]
        assert saved.allowed_modifier_groups is None

        page._load_tag_record_into_editor(blue_hoodie); app.processEvents()
        assert page.tag_effective_base.values()==(hoodie.id,)
        assert page.tag_attributes.values()==(blue.id,)
        assert page.tag_allowed_modifier_editor.values()==(
            "modifier_color","modifier_material",
        )
        assert "Inherited from Base Tag hoodie" in page.tag_reuse_source.text()
    finally:
        page._tag_save_pending=False; page.close(); app.processEvents()


@pytest.mark.parametrize("failure",["generic","pending"])
def test_failed_allowed_details_save_keeps_unrelated_tag_draft(monkeypatch,tmp_path,failure):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from core import TagDatabase

    app=QApplication.instance() or QApplication([])
    page,tag_path,_=_knowledge_page(monkeypatch,tmp_path,tag_count=2)
    page.show(); app.processEvents()
    try:
        record=page.tags.find("workbench tag 0000")
        page._load_tag_record_into_editor(record)
        page._tag_dialog_batch_edit=True
        page.tag_notes.setPlainText("An unsaved meaning draft")
        page.tag_name.setText("A pending display name")
        page._queue_tag_name_save()
        assert page._tag_save_pending
        saved=TagDatabase(tag_path).tags[record.id]

        def fail_policy(*_args,**_kwargs):
            raise RuntimeError("synthetic policy write refused")
        if failure=="pending":
            from core.automation_rule_conversion import RulePairAdmission
            admission=RulePairAdmission(tag_path.parent)
            page.tags.rule_pair_admission=admission
            page._reload_modifier_policies()
            admission.pending_root.mkdir()
            (admission.pending_root/"opaque").write_bytes(b"pending")
        else:
            monkeypatch.setattr(page._modifier_policy_service,"apply",fail_policy)
        assert not page._save_reuse_policy(
            record,("modifier_color",),"Saved policy.",
            operation="manual_policy_edit",
        )
        assert page.tag_notes.toPlainText()=="An unsaved meaning draft"
        assert page.tag_name.text()=="A pending display name"
        assert page._tag_save_pending
        assert "unsaved Tag draft remains available" in page.tag_save_status.text()
        assert "Allowed Details save not confirmed" in page.tag_reuse_feedback.text()
        assert TagDatabase(tag_path).tags[record.id]==saved
    finally:
        page._tag_dialog_batch_edit=False
        page._tag_save_pending=False
        page.close(); app.processEvents()


def test_policy_batch_failure_reenables_editor_without_clearing_undo_or_tag_draft(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    app=QApplication.instance() or QApplication([])
    page,_,_=_knowledge_page(monkeypatch,tmp_path,tag_count=2)
    try:
        page._load_tag_record_into_editor(page.tags.find("workbench tag 0000"))
        page._tag_dialog_batch_edit=True
        page.tag_notes.setPlainText("Pending notes")
        page._tag_save_pending=True
        prior={"result":object()}; page._last_modifier_policy_batch=prior
        page._modifier_policy_save_task=object(); page.tag_editor_panel.setEnabled(False)
        page._modifier_compatibility_save_failed("Synthetic unconfirmed completion")
        assert page.tag_editor_panel.isEnabled() and page._modifier_policy_save_task is None
        assert page._last_modifier_policy_batch is prior
        assert page.tag_notes.toPlainText()=="Pending notes" and page._tag_save_pending
        assert "completion not confirmed" in page.tag_save_status.text()
        assert "recovery records and backups" in page.tag_save_status.text()
    finally:
        page._tag_dialog_batch_edit=False; page._tag_save_pending=False
        page.close(); app.processEvents()


def test_restore_allowed_details_uses_canonical_user_authority_without_projection(
    monkeypatch,tmp_path,
):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication

    app=QApplication.instance() or QApplication([])
    page,_,_=_knowledge_page(monkeypatch,tmp_path,tag_count=3)
    page.show(); app.processEvents()
    try:
        hoodie=page.tags.add_known_tag("hoodie",category="clothing_tops")
        page.tags.save()
        page._modifier_policy_service.apply({
            hoodie.id:("modifier_color",),
        })
        page.tags.tags[hoodie.id].allowed_modifier_groups=None

        page._load_tag_record_into_editor(page.tags.tags[hoodie.id])
        app.processEvents()

        assert page.tag_allowed_modifier_editor.values()==("modifier_color",)
        assert "Explicit reviewed relationship policy" in page.tag_reuse_source.text()
        assert not page.tag_reuse_inherit.isHidden()
    finally:
        page._tag_save_pending=False; page.close(); app.processEvents()


def test_compatibility_allowed_details_can_preview_and_reset_direct_policy(
    monkeypatch,tmp_path,
):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication,QMessageBox
    from core import TagDatabase

    app=QApplication.instance() or QApplication([])
    page,tag_path,module=_knowledge_page(monkeypatch,tmp_path,tag_count=3)
    page.show(); app.processEvents()
    confirmations=[]
    try:
        legacy=page.tags.add_known_tag(
            "legacy policy owner",category="other",
        )
        legacy.allowed_modifier_groups=["modifier_pattern"]
        legacy.relation_extras["allowed_modifier_groups_provenance"]={
            "source":"legacy_fixture",
        }
        page.tags.save()
        page._load_tag_record_into_editor(legacy); app.processEvents()

        assert "Inline compatibility policy" in page.tag_reuse_source.text()
        assert not page.tag_reuse_inherit.isHidden()
        assert page.tag_reuse_inherit.text()=="Reset Direct Policy…"
        assert page.tag_reuse_inherit.accessibleName()==(
            "Reset direct Allowed Details policy"
        )
        monkeypatch.setattr(
            module.QMessageBox,"question",
            lambda *args,**_kwargs:confirmations.append(args) or QMessageBox.Yes,
        )

        page.tag_reuse_inherit.click(); app.processEvents()

        message=str(confirmations[0][2])
        assert "Compatibility policy awaiting review: Pattern" in message
        assert "After reset — No fallback authority" in message
        assert "Image Knowledge" in message and "Metadata" in message
        saved=TagDatabase(tag_path).tags[legacy.id]
        assert saved.allowed_modifier_groups is None
        assert "allowed_modifier_groups_provenance" not in saved.relation_extras
        assert "No reusable modifier policy is set" in page.tag_reuse_summary.text()
        assert page.tag_reuse_inherit.isHidden()
    finally:
        page._tag_save_pending=False; page.close(); app.processEvents()


def test_legacy_modifier_literal_tag_keeps_the_ordinary_reuse_policy_editor(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from core import TagDatabase

    app=QApplication.instance() or QApplication([])
    page,tag_path,_=_knowledge_page(monkeypatch,tmp_path,tag_count=3)
    page.show(); app.processEvents()
    try:
        dirty=page.tags.add_known_tag("dirty",category="dirty")
        page.tags.save()

        page._load_tag_record_into_editor(dirty); app.processEvents()
        assert "No reusable modifier policy" in page.tag_reuse_summary.text()
        assert not page.tag_reuse_policy_host.isHidden()
        assert page.tag_modifier_compatibility_host.isHidden()
        assert not page.tag_allowed_modifier_editor.isHidden()

        page._tag_reuse_policy_changed(("pattern",)); app.processEvents()
        saved=TagDatabase(tag_path).tags[dirty.id]
        assert saved.allowed_modifier_groups is None
        assert "Explicit reviewed relationship policy" in page.tag_reuse_source.text()
    finally:
        page._tag_save_pending=False; page.close(); app.processEvents()


def test_reviewed_modifier_role_decision_updates_tag_details_without_moving_tag(
    monkeypatch,tmp_path,
):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from core.modifier_role_decisions import (
        KEEP_ORDINARY,RETAIN_MODIFIER_ROLE,ModifierRoleDecisionService,
    )

    app=QApplication.instance() or QApplication([])
    page,_,module=_knowledge_page(monkeypatch,tmp_path,tag_count=3)
    page.show(); app.processEvents()
    try:
        dirty=page.tags.add_known_tag("dirty",category="dirty")
        page.tags.save()
        service=ModifierRoleDecisionService(
            page.tags,page.categories,page.foundation,
            default_path=module.DEFAULTS_DIR/"relationships.json",
            user_path=module.RELATIONSHIPS_PATH,
        )
        candidate=service.inventory().candidates[0]
        service.apply(service.preview(
            dirty.id,candidate.fingerprint,RETAIN_MODIFIER_ROLE,
            family_id="modifier_pattern",
        ))

        page.refresh_all(reload=True)
        current=page.tags.tags[dirty.id]
        page._load_tag_record_into_editor(current); app.processEvents()
        assert "Pattern modifier value" in page.tag_reuse_summary.text()
        assert not page.tag_modifier_compatibility_host.isHidden()
        assert current.category=="dirty"

        candidate=service.inventory().candidates[0]
        service.apply(service.preview(
            dirty.id,candidate.fingerprint,KEEP_ORDINARY,
        ))
        page.refresh_all(reload=True)
        current=page.tags.tags[dirty.id]
        page._load_tag_record_into_editor(current); app.processEvents()
        assert "No reusable modifier policy" in page.tag_reuse_summary.text()
        assert page.tag_modifier_compatibility_host.isHidden()
        assert not page.tag_reuse_policy_host.isHidden()
        assert current.category=="dirty"
    finally:
        page._tag_save_pending=False; page.close(); app.processEvents()


def test_unavailable_modifier_role_store_fails_lexical_candidates_closed(
    monkeypatch,tmp_path,
):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication

    app=QApplication.instance() or QApplication([])
    page,_,module=_knowledge_page(monkeypatch,tmp_path,tag_count=3)
    page.show(); app.processEvents()
    try:
        striped=page.tags.add_known_tag("striped",category="striped")
        page.tags.save()
        module.RELATIONSHIPS_PATH.parent.mkdir(parents=True,exist_ok=True)
        module.RELATIONSHIPS_PATH.write_text("not valid json",encoding="utf-8")

        page._reload_modifier_roles()
        page._load_tag_record_into_editor(striped); app.processEvents()

        assert page._modifier_role_error
        assert page.foundation.modifier_for_tag(
            striped,page.categories,page._modifier_roles,
        ) is None
        assert page.tag_modifier_compatibility_host.isHidden()
        assert "failing closed as ordinary" in page.tag_reuse_source.text()
    finally:
        page._tag_save_pending=False; page.close(); app.processEvents()


def test_modifier_compatibility_workspace_is_bounded_searchable_and_staged(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication,QDialog
    from qt_app.knowledge_page import (
        ModifierCompatibilityBatchPreviewDialog,ModifierCompatibilityDialog,
    )

    app=QApplication.instance() or QApplication([])
    page,_,module=_knowledge_page(monkeypatch,tmp_path,tag_count=3)
    try:
        striped=page.tags.add_known_tag("striped",category="striped")
        for index in range(1_222):
            record=page.tags.add_known_tag(f"policy base {index:04d}",category="other")
            record.allowed_modifier_groups=["pattern"]
            record.relation_extras["allowed_modifier_groups_provenance"]={
                "source":"modifier_policy_migration" if index==0 else "reviewed_test",
                "reviewed_at":"2026-08-04T12:00:00+00:00",
            }
        page.tags.save()
        from core.allowed_dimension_policy import AllowedDimensionPolicyUpdate,AllowedDimensionValueScope,VALUE_SCOPE_ONLY
        page._modifier_policy_service.apply({
            record.id:AllowedDimensionPolicyUpdate(
                ("modifier_pattern",),(AllowedDimensionValueScope("modifier_pattern",VALUE_SCOPE_ONLY,(striped.id,)),),
            )
            for record in page.tags.tags.values()
            if record.display.startswith("policy base ")
        })
        page._reload_modifier_roles()
        modifier=page.foundation.modifier_for_tag(striped,page.categories); assert modifier is not None
        dialog=ModifierCompatibilityDialog(
            page.tags,page.categories,page.foundation,striped,modifier,
            policy_service=page._modifier_policy_service,
            pool=ImmediatePool(),parent=page,
        )
        dialog._start_load(); app.processEvents()
        assert dialog.model.total_count==1_222
        assert dialog.model.rowCount()==dialog.PAGE_SIZE
        assert dialog.model.columnCount()==5
        assert "1,222 total compatible" in dialog.result_count.text()

        dialog.source_filter.setCurrentIndex(dialog.source_filter.findData("canonical")); app.processEvents()
        assert dialog.model.total_count==1_222
        from PySide6.QtCore import QItemSelectionModel
        first=dialog.model.stable_id(dialog.model.index(0,0))
        dialog.results.selectionModel().select(
            dialog.model.index(0,0),
            QItemSelectionModel.Select|QItemSelectionModel.Rows,
        ); app.processEvents()
        assert not dialog.retain_button.isEnabled()
        assert first in dialog.selection_context.text()
        assert "Exact value under review: striped in Pattern (modifier_pattern)" in dialog.selection_context.text()
        assert "complete selection" in dialog.results.accessibleDescription()

        dialog.source_filter.setCurrentIndex(dialog.source_filter.findData("all"))
        removed=tuple(
            stable_id for stable_id in dialog.original_ids()
        )[:350]
        dialog.stage_removed_tag_ids(removed); app.processEvents()
        added=next(
            stable_id for stable_id in page.tags.tags
            if stable_id!=striped.id and stable_id not in dialog.original_ids()
        )
        dialog.stage_added_tag_ids((added,)); app.processEvents()
        assert len(dialog.requested_ids())==873
        assert dialog.model.rowCount()==dialog.PAGE_SIZE
        assert "1 allowance" in dialog.staged_status.text()
        assert "350 exclusions" in dialog.staged_status.text()
        assert dialog.save_button.isEnabled()
        assert dialog.save_button.text()=="Review and Save…"
        dialog.resize(1120,720); dialog.show(); app.processEvents()
        assert dialog.results.height()>=220
        assert dialog.selection_context.isVisible()
        assert dialog.save_button.isVisible()

        preview_rows=dialog.staged_preview_rows()
        assert len(preview_rows)==351
        assert sum(row.columns[3]=="Allow exact value" for row in preview_rows)==1
        assert sum(row.columns[3]=="Exclude exact value" for row in preview_rows)==350
        added_preview=next(row for row in preview_rows if row.stable_id==added)
        assert added_preview.columns[1]==added
        assert added_preview.columns[4].startswith("Needs review")
        assert added_preview.columns[5]=="Only 1 chosen branch/Tag rule; allows striped"
        assert added_preview.columns[4]!=added_preview.columns[5]
        removed_preview=next(row for row in preview_rows if row.stable_id in removed)
        assert removed_preview.columns[4]=="Only 1 chosen branch/Tag rule; allows striped"
        assert removed_preview.columns[5]=="Only 0 chosen branch/Tag rules; excludes striped"

        preview=ModifierCompatibilityBatchPreviewDialog(
            preview_rows,group_label="Pattern",modifier_label=striped.display,
            parent=dialog,
        )
        preview.resize(1080,640); preview.show(); app.processEvents()
        assert preview.model.total_count==351
        assert preview.model.rowCount()==preview.PAGE_SIZE
        assert "351 affected Base Tag policies" in preview.summary.text()
        assert "reusable System Knowledge" in preview.authority.text()
        assert "does not change Image Knowledge" in preview.authority.text()
        assert preview.tree.height()>=300
        assert preview.tree.horizontalScrollBar().maximum()==0
        assert preview.apply_button.isVisible()
        preview.load_more.click(); app.processEvents()
        assert preview.model.rowCount()==351
        preview.reject()

        stale_record=page.tags.tags.pop(removed[0]); page.tags._rebuild_lookup()
        stale_messages=[]
        monkeypatch.setattr(
            module.QMessageBox,"warning",
            lambda _parent,_title,message,*_args:stale_messages.append(message),
        )
        dialog.save_button.click(); app.processEvents()
        assert stale_messages and "no partial preview or save" in stale_messages[0]
        assert dialog.result()!=QDialog.Accepted
        page.tags.tags[stale_record.id]=stale_record; page.tags._rebuild_lookup()

        monkeypatch.setattr(
            ModifierCompatibilityBatchPreviewDialog,"exec",
            lambda self:QDialog.Rejected,
        )
        dialog.save_button.click(); app.processEvents()
        assert dialog.result()!=QDialog.Accepted
        monkeypatch.setattr(
            ModifierCompatibilityBatchPreviewDialog,"exec",
            lambda self:QDialog.Accepted,
        )
        dialog.save_button.click(); app.processEvents()
        assert dialog.result()==QDialog.Accepted
    finally:
        page._tag_save_pending=False; page.close(); app.processEvents()


def test_modifier_policy_picker_can_create_missing_base_tag_and_stage_it(
    monkeypatch,tmp_path,
):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication,QDialog
    from core import ConfirmedTagIdentityService
    from qt_app.knowledge_page import ModifierCompatibilityDialog
    from qt_app.tag_relationship_editor import TagReferencePickerDialog

    app=QApplication.instance() or QApplication([])
    page,_,_=_knowledge_page(monkeypatch,tmp_path,tag_count=3)
    try:
        striped=page.tags.add_known_tag("striped",category="striped")
        modifier=page.foundation.modifier_for_tag(
            striped,page.categories,page._modifier_roles,
        )
        assert modifier is not None
        review=ModifierCompatibilityDialog(
            page.tags,page.categories,page.foundation,striped,modifier,
            policy_service=page._modifier_policy_service,
            pool=ImmediatePool(),parent=page,
        )
        review._start_load(); app.processEvents()
        assert page.tags.find("pants") is None
        consequence=(
            "The Modifier Pattern policy remains staged until Review and Save; "
            "no Image Knowledge, TXT, Metadata, or image files change."
        )
        picker=TagReferencePickerDialog(
            page.tags,page.categories,
            title="Add Base Tag that allows Modifier Pattern",
            exclude_ids={striped.id},allow_identity_creation=True,
            identity_source="modifier_compatibility_policy",
            identity_service=ConfirmedTagIdentityService(page.tags),
            identity_create_label="Create New Tag…",
            identity_consequence=consequence,
        )
        picker.show(); app.processEvents()
        picker.search.setText("pants"); app.processEvents()

        assert picker.model.total_count==0
        assert picker.create_exact_button.text()=="Create New Tag…"
        assert picker.create_exact_button.isVisible()
        assert consequence in picker.identity_notice.text()
        assert "uncategorized SDXL Tag" in picker.exact_status.text()
        monkeypatch.setattr(
            picker,"_confirm_identity_creation",lambda _value:True,
        )
        picker._resolve_exact_search()

        created=page.tags.find("pants")
        assert created is not None
        assert created.category=="uncategorized"
        assert created.provenance[-1]["source"]=="modifier_compatibility_policy"
        assert picker.result()==QDialog.Accepted
        assert picker.selected_tag_id()==created.id

        review.stage_added_tag_ids((created.id,)); app.processEvents()
        assert created.id in review.requested_ids()
        assert created.id not in review.original_ids()
        assert "1 allowance" in review.staged_status.text()
        assert created.allowed_modifier_groups is None
        review.close(); picker.close()
    finally:
        page._tag_save_pending=False; page.close(); app.processEvents()


def test_modifier_policy_add_action_enables_shared_identity_creation(
    monkeypatch,tmp_path,
):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication,QDialog
    import qt_app.knowledge_page as module
    from qt_app.knowledge_page import ModifierCompatibilityDialog

    app=QApplication.instance() or QApplication([])
    page,_,_=_knowledge_page(monkeypatch,tmp_path,tag_count=3)
    captures=[]
    created=page.tags.add_known_tag("newly created policy base",category="other")
    striped=page.tags.add_known_tag("striped",category="striped")
    modifier=page.foundation.modifier_for_tag(
        striped,page.categories,page._modifier_roles,
    )
    assert modifier is not None

    class AcceptedPicker:
        def __init__(self,*_args,**kwargs):captures.append(kwargs)
        def exec(self):return QDialog.Accepted
        def selected_tag_id(self):return created.id

    monkeypatch.setattr(module,"TagReferencePickerDialog",AcceptedPicker)
    try:
        review=ModifierCompatibilityDialog(
            page.tags,page.categories,page.foundation,striped,modifier,
            policy_service=page._modifier_policy_service,
            pool=ImmediatePool(),parent=page,
        )
        review._start_load(); app.processEvents()
        review._choose_base_tag(); app.processEvents()

        assert captures[0]["allow_identity_creation"] is True
        assert captures[0]["identity_source"]=="modifier_compatibility_policy"
        assert captures[0]["identity_create_label"]=="Create New Tag…"
        assert "Review and Save" in captures[0]["identity_consequence"]
        assert created.id in review.requested_ids()
        assert created.id not in review.original_ids()
        review.close()
    finally:
        page._tag_save_pending=False; page.close(); app.processEvents()


def test_modifier_value_scope_editor_supports_fast_broad_and_filtered_narrow_choices(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from core.allowed_dimension_policy import (
        AllowedDimensionPolicyResolution,AllowedDimensionValueScope,
        VALUE_SCOPE_ALL,VALUE_SCOPE_ALL_EXCEPT,VALUE_SCOPE_ONLY,
    )
    from qt_app.knowledge_page import ModifierValueScopeDialog

    app=QApplication.instance() or QApplication([]); page,_,_=_knowledge_page(monkeypatch,tmp_path,tag_count=1)
    try:
        animal=page.tags.add_known_tag("animal",category="species")
        striped=page.tags.add_known_tag("striped",category="modifier_pattern")
        checkered=page.tags.add_known_tag("checkered",category="modifier_pattern")
        policy=AllowedDimensionPolicyResolution(tag_id=animal.id,groups=("modifier_pattern",),source_kind="explicit",value_scopes=(AllowedDimensionValueScope("modifier_pattern"),))
        dialog=ModifierValueScopeDialog(animal,policy,page._modifier_definitions(),{"modifier_pattern":"Pattern"})
        dialog.show(); app.processEvents(); assert not dialog.tabs.isTabEnabled(0) and dialog.tabs.currentIndex()==1; dialog.mode.setCurrentIndex(dialog.mode.findData(VALUE_SCOPE_ONLY)); dialog.search.setText("striped"); app.processEvents(); dialog.check_matching.click(); app.processEvents()
        update=dialog.policy_update(); scope=update.value_scopes[0]
        assert scope.mode==VALUE_SCOPE_ONLY
        assert scope.value_ids==(striped.id,)
        assert checkered.id not in scope.value_ids
        assert "future collection members are not added" in dialog.status.text()

        dialog.mode.setCurrentIndex(dialog.mode.findData(VALUE_SCOPE_ALL)); app.processEvents()
        scope=dialog.policy_update().value_scopes[0]
        assert scope.mode==VALUE_SCOPE_ALL and not scope.value_ids
        assert not dialog.values.isEnabled()
        assert "current and future reviewed Tag" in dialog.status.text()

        dialog.mode.setCurrentIndex(dialog.mode.findData(VALUE_SCOPE_ALL_EXCEPT)); dialog.search.clear(); app.processEvents()
        dialog.check_matching.click(); dialog.search.setText("striped"); app.processEvents(); dialog.clear_matching.click(); app.processEvents()
        update=dialog.policy_update(); scope=update.value_scopes[0]
        assert scope.mode==VALUE_SCOPE_ALL_EXCEPT
        assert scope.value_ids==(checkered.id,)
        assert "1 always excluded" in dialog.count.text()
        dialog.close()

        page._modifier_policy_service.apply({animal.id:update})
        page._reload_modifier_roles(); page._load_tag_record_into_editor(animal); app.processEvents()
        assert page._save_reuse_policy(
            animal,("modifier_pattern","modifier_color"),"Saved test policy.",
            operation="manual_policy_edit",
        )
        saved=page._modifier_policy_service.effective_for_tag(animal.id)
        assert saved.scope_for("modifier_pattern")==update.value_scopes[0]
        assert saved.scope_for("modifier_color").needs_review
    finally:
        page._tag_save_pending=False; page.close(); app.processEvents()


def test_modifier_value_scope_editor_bounds_twenty_thousand_values(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from core import TagRecord
    from core.allowed_dimension_policy import (
        AllowedDimensionPolicyResolution,AllowedDimensionValueScope,VALUE_SCOPE_ONLY,
    )
    from qt_app.knowledge_page import ModifierValueScopeDialog

    app=QApplication.instance() or QApplication([])
    values=tuple(
        TagRecord(id=f"pattern_{index:05d}",display=f"pattern value {index:05d}")
        for index in range(20_000)
    )
    policy=AllowedDimensionPolicyResolution(
        tag_id="animal",groups=("modifier_pattern",),source_kind="explicit",
        value_scopes=(AllowedDimensionValueScope("modifier_pattern"),),
    )
    branch_records={
        f"pattern_branch_{index:05d}":SimpleNamespace(
            id=f"pattern_branch_{index:05d}",
            name=f"Pattern branch {index:05d}",
        )
        for index in range(20_000)
    }
    categories=SimpleNamespace(
        categories=branch_records,
        path_ids=lambda stable_id:["modifier_pattern",stable_id],
        path_label=lambda stable_id:f"Patterns → {branch_records[stable_id].name}",
        modifier_family_source=lambda _stable_id:"modifier_pattern",
    )
    dialog=ModifierValueScopeDialog(
        TagRecord(id="animal",display="animal"),policy,
        {"modifier_pattern":values},{"modifier_pattern":"Pattern"},
        categories=categories,
    )
    try:
        dialog.show(); app.processEvents()
        assert dialog.values.topLevelItemCount()==dialog.PAGE_SIZE
        assert "200 of 20,000 matching Tags" in dialog.count.text()
        assert dialog.branches.topLevelItemCount()==dialog.PAGE_SIZE
        assert "200 of 20,000 matching descendant branches" in dialog.branch_count.text()
        dialog.mode.setCurrentIndex(dialog.mode.findData(VALUE_SCOPE_ONLY)); app.processEvents()
        dialog.check_matching.click(); app.processEvents()
        dialog.branch_primary.click(); app.processEvents()
        scope=dialog.policy_update().value_scopes[0]
        assert len(scope.value_ids)==20_000
        assert len(scope.category_ids)==20_000
        assert dialog.values.topLevelItemCount()==dialog.PAGE_SIZE
        assert "20,000 always allowed" in dialog.count.text()
    finally:
        dialog.close(); app.processEvents()


def test_modifier_value_scope_editor_combines_dynamic_branches_and_exact_overrides(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from core.allowed_dimension_policy import (
        AllowedDimensionPolicyResolution,AllowedDimensionValueScope,
        VALUE_SCOPE_ONLY,
    )
    from qt_app.knowledge_page import ModifierValueScopeDialog,_value_scope_with_exact

    app=QApplication.instance() or QApplication([])
    page,_,_=_knowledge_page(monkeypatch,tmp_path,tag_count=1)
    try:
        fabrics=page.categories.add("Fabric patterns",parent_id="modifier_pattern")
        novelty=page.categories.add("Novelty",parent_id=fabrics.id)
        animal=page.tags.add_known_tag("animal",category="species")
        striped=page.tags.add_known_tag("striped",category=fabrics.id)
        stars=page.tags.add_known_tag("stars",category=novelty.id)
        definitions=page.foundation.modifier_group_definitions(
            page.tags,page.categories,
        )
        policy=AllowedDimensionPolicyResolution(
            tag_id=animal.id,groups=("modifier_pattern",),source_kind="explicit",
            value_scopes=(AllowedDimensionValueScope("modifier_pattern"),),
        )
        dialog=ModifierValueScopeDialog(
            animal,policy,definitions,{"modifier_pattern":"Pattern"},
            tags=page.tags,categories=page.categories,
        )
        dialog.show(); app.processEvents()
        dialog.mode.setCurrentIndex(dialog.mode.findData(VALUE_SCOPE_ONLY))
        dialog.branch_search.setText("Fabric patterns"); app.processEvents()
        dialog.branch_primary.click(); app.processEvents()
        dialog.branch_search.setText("Novelty"); app.processEvents()
        dialog.branch_opposite.click(); app.processEvents()
        dialog.search.setText("striped"); app.processEvents()
        dialog.opposite_matching.click(); app.processEvents()
        scope=dialog.policy_update().value_scopes[0]
        assert scope.category_ids==(fabrics.id,)
        assert scope.exception_category_ids==(novelty.id,)
        assert scope.exception_value_ids==(striped.id,)
        assert not scope.allows(striped.id,page.categories.path_ids(striped.category))
        assert not scope.allows(stars.id,page.categories.path_ids(stars.category))
        allowed_stars=_value_scope_with_exact(
            scope,stars.id,allowed=True,
            category_path_ids=page.categories.path_ids(stars.category),
        )
        assert stars.id in allowed_stars.value_ids
        assert allowed_stars.allows(
            stars.id,page.categories.path_ids(stars.category),
        )
        assert "deepest selected branch" in dialog.notice.text()
        assert dialog.tabs.tabText(0)=="Category branches"
        assert dialog.tabs.tabText(1)=="Exact Tag overrides"
        assert dialog.tabs.isTabEnabled(0)
        dialog.close()
    finally:
        page._tag_save_pending=False; page.close(); app.processEvents()


def test_modifier_compatibility_batch_saves_once_for_multiple_base_tags(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from core import TagDatabase

    app=QApplication.instance() or QApplication([])
    page,tag_path,_=_knowledge_page(monkeypatch,tmp_path,tag_count=3)
    try:
        striped=page.tags.add_known_tag("striped",category="striped")
        bases=[]
        for name in ("shirt","hoodie","skirt"):
            base=page.tags.add_known_tag(name,category="other"); base.allowed_modifier_groups=["pattern","color"]; bases.append(base)
        page.tags.save()
        from core.allowed_dimension_policy import AllowedDimensionPolicyUpdate,AllowedDimensionValueScope,VALUE_SCOPE_ONLY
        page._modifier_policy_service.apply({
            base.id:AllowedDimensionPolicyUpdate(
                ("modifier_pattern","modifier_color"),(
                    AllowedDimensionValueScope("modifier_pattern",VALUE_SCOPE_ONLY,(striped.id,)),
                    AllowedDimensionValueScope("modifier_color"),
                ),
            ) for base in bases
        })
        page._reload_modifier_roles()
        assert page._apply_modifier_compatibility_request(
            striped.id,"pattern",tuple(base.id for base in bases),(bases[0].id,),
            reviewed_ids=(bases[0].id,),
        )
        app.processEvents()
        manifests=tuple(
            (tag_path.parent/"backups"/"relationship-allowed-dimensions").glob(
                "*/recovery.json"
            )
        )
        assert len(manifests)==2
        assert all(
            json.loads(manifest.read_text(encoding="utf-8"))["status"]=="complete"
            for manifest in manifests
        )
        saved=TagDatabase(tag_path)
        assert all(
            saved.tags[base.id].allowed_modifier_groups is None for base in bases
        )
        from core.knowledge_relationships import ALLOWED_DIMENSION
        from core.relationship_store import RelationshipStore
        relationships=RelationshipStore(
            tmp_path/"user"/"relationships.json"
        ).relationships.values()
        assert {
            relationship.source_endpoint.id
            for relationship in relationships
            if relationship.kind==ALLOWED_DIMENSION and not relationship.disabled
        }=={base.id for base in bases}
        retained_pattern=next(
            relationship for relationship in relationships
            if relationship.kind==ALLOWED_DIMENSION
            and not relationship.disabled
            and relationship.source_endpoint.id==bases[0].id
            and relationship.target_endpoints[0].id=="modifier_pattern"
        )
        assert dict(retained_pattern.details)["operation"]=="retain"
        assert dict(retained_pattern.details)["reviewed_family_id"]=="modifier_pattern"

        assert page._undo_last_modifier_compatibility_batch()
        app.processEvents()
        manifests=tuple(
            (tag_path.parent/"backups"/"relationship-allowed-dimensions").glob(
                "*/recovery.json"
            )
        )
        assert len(manifests)==3
        restored=TagDatabase(tag_path)
        assert all(
            restored.tags[base.id].allowed_modifier_groups is None
            for base in bases
        )
        assert page._last_modifier_policy_batch is None
        assert (
            f"Undid the last {page._modifier_group_label('modifier_pattern')} compatibility batch"
            in page.tag_save_status.text()
        )
        assert not page._apply_modifier_compatibility_request(
            striped.id,"pattern",("missing-base-tag",),(),
        )
        assert "1 staged Base Tag record is no longer available" in page.tag_save_status.text()
    finally:
        page._tag_save_pending=False; page.close(); app.processEvents()


def test_modifier_compatibility_batch_restores_memory_and_disk_when_save_fails(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from core import TagDatabase

    app=QApplication.instance() or QApplication([])
    page,tag_path,_=_knowledge_page(monkeypatch,tmp_path,tag_count=3)
    try:
        striped=page.tags.add_known_tag("striped",category="other")
        shirt=page.tags.add_known_tag("shirt",category="other")
        shirt.allowed_modifier_groups=["pattern","color"]
        shirt.relation_extras["allowed_modifier_groups_provenance"]={
            "source":"reviewed_test","reviewed_at":"2026-08-04T12:00:00+00:00",
        }
        page.tags.save()
        before=tag_path.read_bytes()
        relationship_path=tmp_path/"user"/"relationships.json"
        relationship_before=(
            relationship_path.read_bytes() if relationship_path.exists() else None
        )

        import core.allowed_dimension_policy as policy_module
        atomic_json=policy_module._atomic_json
        def failed_tag_write(path,payload):
            if path==tag_path:
                raise OSError("simulated verified-write failure")
            return atomic_json(path,payload)
        monkeypatch.setattr(policy_module,"_atomic_json",failed_tag_write)

        assert page._apply_modifier_compatibility_request(
            striped.id,"pattern",(shirt.id,),(),
        )
        app.processEvents()
        current=page.tags.tags[shirt.id]
        assert current.allowed_modifier_groups==["pattern","color"]
        assert current.relation_extras["allowed_modifier_groups_provenance"]["source"]=="reviewed_test"
        assert tag_path.read_bytes()==before
        assert (
            relationship_path.read_bytes() if relationship_path.exists() else None
        )==relationship_before
        assert TagDatabase(tag_path).tags[shirt.id].allowed_modifier_groups==["pattern","color"]
        assert page._modifier_policy_save_task is None
        assert page.tag_editor_panel.isEnabled()
        assert "was not saved" in page.tag_save_status.text()
    finally:
        page._tag_save_pending=False; page.close(); app.processEvents()


def test_modifier_compatibility_batch_blocks_application_close_until_save_finishes(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication

    app=QApplication.instance() or QApplication([])
    page,_,_=_knowledge_page(monkeypatch,tmp_path,tag_count=3)
    try:
        blocked=[]
        page._modifier_policy_save_task=object()
        monkeypatch.setattr(
            "qt_app.knowledge_page.QMessageBox.information",
            lambda *_args:blocked.append(True),
        )
        assert not page.confirm_discard_order_changes()
        assert blocked==[True]
    finally:
        page._modifier_policy_save_task=None
        page._tag_save_pending=False; page.close(); app.processEvents()


def test_system_knowledge_safe_fixes_are_scanned_and_reviewed_in_tag_encyclopedia(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    import qt_app.system_knowledge_maintenance_widget as maintenance_module

    app=QApplication.instance() or QApplication([]); page,_,module=_knowledge_page(monkeypatch,tmp_path,tag_count=3)
    seen={}
    class ReviewDialog:
        def __init__(self,report,categories,parent=None):seen.update(report=report,categories=categories,parent=parent)
        def exec(self):return module.QDialog.Rejected
    try:
        record=next(iter(page.tags.tags.values())); record.display="black shirt"; record.category="uncategorized"; page.tags._rebuild_lookup(); page.tags.save()
        state=page.state; state.dataset.images=[]
        active=[]
        state.begin_long_operation=lambda owner,message:(active.append((owner,message)) or True,None)
        state.finish_long_operation=lambda owner:active.append(("finished",owner))
        monkeypatch.setattr(maintenance_module,"CATEGORIES_PATH",tmp_path/"categories.json")
        monkeypatch.setattr(maintenance_module,"DISCOVERED_TAGS_PATH",tmp_path/"discovered.json")
        monkeypatch.setattr(maintenance_module,"KnowledgeSafeFixReviewDialog",ReviewDialog)
        assert page.open_function(
            "knowledge.system_knowledge.safe_fixes",
            {"origin":"tag_encyclopedia","kind":"system_knowledge"},
        )
        maintenance=page.system_knowledge_maintenance
        assert page.workspace_stack.currentWidget() is maintenance
        assert maintenance._report is None and "did not run a job" in maintenance.status.text()
        assert maintenance.review_button.property("primary") is True
        assert maintenance.scan_button.property("primary") is False
        maintenance.review_safe_fixes(); app.processEvents()
        assert seen["parent"] is maintenance and seen["report"].changes
        assert maintenance.review_button.property("primary") is True
        assert page.tags.tags[record.id].category=="uncategorized"
        assert active[0][0]=="knowledge" and active[-1]==("finished","knowledge")

        changed=[]
        class ApplyDialog(ReviewDialog):
            def exec(self):return module.QDialog.Accepted
            def selected_tag_ids(self):return {record.id}
            def selected_discovery_names(self):return set()
        monkeypatch.setattr(maintenance_module,"KnowledgeSafeFixReviewDialog",ApplyDialog)
        maintenance.knowledge_changed.connect(lambda:changed.append(True))
        maintenance.review_safe_fixes(); app.processEvents()
        assert page.tags.tags[record.id].category=="clothing_tops"
        manifests=list(page.tags.path.parent.joinpath(
            "backups","system-knowledge-curation",
        ).glob("*/recovery.json"))
        assert changed and len(manifests)==1
        assert json.loads(manifests[0].read_text(encoding="utf-8"))["status"]=="complete"
        assert "Image-facing data was unchanged" in maintenance.status.text()
        assert str(manifests[0].parent) in maintenance.status.text()
    finally:
        page.close(); app.processEvents()


def test_system_knowledge_safe_fix_action_hierarchy_follows_report_state(
    monkeypatch,tmp_path,
):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    import qt_app.system_knowledge_maintenance_widget as maintenance_module

    app=QApplication.instance() or QApplication([])
    page,_,_module=_knowledge_page(monkeypatch,tmp_path,tag_count=3)
    try:
        maintenance=page.system_knowledge_maintenance
        assert maintenance.review_button.isEnabled()
        assert maintenance.review_button.property("primary") is True
        assert maintenance.scan_button.property("primary") is False

        maintenance._report=SimpleNamespace(changes=(),discovery_names=())
        maintenance._sync_action_state()
        assert not maintenance.review_button.isEnabled()
        assert maintenance.review_button.property("primary") is False
        assert maintenance.scan_button.property("primary") is False

        maintenance._report=SimpleNamespace(
            changes=(),discovery_names=("already known",),
        )
        maintenance._sync_action_state()
        assert maintenance.review_button.isEnabled()
        assert maintenance.review_button.property("primary") is True
        assert maintenance._has_safe_fixes()

        opened=[]
        class ReviewDialog:
            def __init__(self,report,_categories,parent=None):
                opened.append((report,parent))
            def exec(self):
                return 0
        monkeypatch.setattr(
            maintenance_module,"KnowledgeSafeFixReviewDialog",ReviewDialog,
        )
        maintenance.review_safe_fixes()
        assert opened==[(maintenance._report,maintenance)]
    finally:
        page.close(); app.processEvents()


def test_tag_encyclopedia_review_views_filter_stable_tags_without_clearing_search(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication

    app=QApplication.instance() or QApplication([]); page,_,_=_knowledge_page(monkeypatch,tmp_path,tag_count=5); page.show(); app.processEvents()
    try:
        workspace=page.category_workspace; record=workspace.session._state.tags[page.tags.find("workbench tag 0000").id]
        record.category="uncategorized"; page._refresh_review_views(); app.processEvents()
        assert [page.knowledge_review_view.itemData(index) for index in range(page.knowledge_review_view.count())]==[
            "all","needs_organization","sensitivity","missing_relationships",
        ]
        assert "Needs organization (1)"==page.knowledge_review_view.itemText(page.knowledge_review_view.findData("needs_organization"))

        page.knowledge_search.setText("workbench tag 0002"); page._activate_review_view("needs_organization"); app.processEvents()
        assert page.knowledge_search.text()=="workbench tag 0002"
        assert workspace._review_filter_tag_ids==frozenset((record.id,))
        assert workspace.structure_tree.topLevelItemCount()==0
        assert workspace.selected_key is None
        assert workspace.gallery.isHidden() and not workspace.add_tag_button.isEnabled()

        page.knowledge_search.clear(); app.processEvents()
        uncategorized=workspace.structure_tree.findItems(
            "Uncategorized",Qt.MatchExactly|Qt.MatchRecursive,0,
        )[0]
        workspace.structure_tree.setCurrentItem(uncategorized); app.processEvents()
        assert workspace._key(uncategorized)==("category","uncategorized")
        assert tuple(chip.value for chip in workspace.membership_chips._chips)==(record.display,)
        assert "Review view: Needs organization contains 1 SDXL Tag across 1 category." in workspace.status.text()
        assert page.workbench.isVisible()
    finally:
        page.close(); app.processEvents()


def test_filtered_review_keeps_just_resolved_category_and_reveals_all_tags(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication
    from core import CategoryRegistry
    from core.category_base_relationships import category_base_relationship_id
    from core.relationship_store import RelationshipStore

    app=QApplication.instance() or QApplication([]); page,_,_=_knowledge_page(monkeypatch,tmp_path,tag_count=4); page.show(); app.processEvents()
    try:
        workspace=page.category_workspace; category_id=page.categories.find_id_by_label("Image")
        anchor=next(record for record in workspace.session.all_tags() if record.category==category_id)
        dependency_events=[]
        page.state.events.subscribe(
            "knowledge_changed",lambda **payload:dependency_events.append(payload),
        )
        page._activate_review_view("missing_relationships"); app.processEvents()
        pending=[workspace.structure_tree.topLevelItem(index) for index in range(workspace.structure_tree.topLevelItemCount())]; item=None
        while pending:
            candidate=pending.pop()
            if candidate.data(0,Qt.UserRole)==("category",category_id):item=candidate; break
            pending.extend(candidate.child(index) for index in range(candidate.childCount()))
        assert item is not None
        workspace.structure_tree.setCurrentItem(item); app.processEvents()
        assert workspace.review_filter_group.isVisible()
        assert workspace.review_filter_group.title()=="Filtered review: Missing relationships"
        assert "not proof that every Tag needs another relationship" in workspace.review_filter_summary.text()

        assert workspace.set_category_base_tag(category_id,anchor.id); app.processEvents()

        restored=CategoryRegistry(workspace.categories.default_path,workspace.categories.user_path)
        assert restored.get(category_id).base_tag_id==""
        restored.configure_category_base_authority(
            RelationshipStore(tmp_path/"user"/"relationships.json").relationships.values(),
        )
        direct_base=restored.direct_category_base(category_id)
        assert direct_base.policy=="own" and direct_base.base_tag_id==anchor.id
        affected={
            record.id for record in workspace.session.all_tags()
            if record.category==category_id
        }
        assert dependency_events[-1]["dependency_kind"]=="relationship"
        assert dependency_events[-1]["complete"] is True
        assert set(dependency_events[-1]["tag_ids"])==affected
        assert dependency_events[-1]["relationship_ids"]==(
            category_base_relationship_id(category_id),
        )

        workspace._undo(); app.processEvents()
        assert dependency_events[-1]["dependency_kind"]=="relationship"
        assert dependency_events[-1]["complete"] is True
        assert set(dependency_events[-1]["tag_ids"])==affected
        assert dependency_events[-1]["relationship_ids"]==(
            category_base_relationship_id(category_id),
        )
        workspace._redo(); app.processEvents()
        assert set(dependency_events[-1]["tag_ids"])==affected
        assert workspace.selected_key==("category",category_id)
        current=workspace.structure_tree.currentItem()
        assert current is not None and current.data(0,Qt.UserRole)==("category",category_id)
        assert "has 0 remaining matches and stays visible" in workspace.review_filter_summary.text()
        assert workspace.membership_label.text()=="Missing relationships (0)"

        page.knowledge_review_view.setCurrentIndex(
            page.knowledge_review_view.findData("all")
        ); app.processEvents()
        assert page.knowledge_review_view.currentData()=="all"
        assert workspace._review_filter_tag_ids is None
        assert not workspace.review_filter_group.isVisible()
        assert workspace.session.get(category_id) is not None
    finally:
        page.close(); app.processEvents()


def test_missing_relationships_uses_unique_exact_category_anchor_once(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication

    app=QApplication.instance() or QApplication([]); page,_,_=_knowledge_page(monkeypatch,tmp_path,tag_count=4); page.show(); app.processEvents()
    try:
        workspace=page.category_workspace
        live_image_records=[record for record in page.tags.tags.values() if record.category=="image"]
        live_image_records[0].display="image"
        live_image_records[1].display="blue image"
        page.tags._rebuild_lookup(); page.tags.save(); workspace.reload_from_live()
        image_records=[record for record in workspace.session.all_tags() if record.category=="image"]
        anchor=next(record for record in image_records if record.display=="image")
        member=next(record for record in image_records if record.display=="blue image")

        page._refresh_review_views(); app.processEvents()
        missing=page._review_view_sets()["missing_relationships"]
        assert not {record.id for record in image_records}.intersection(missing)
        assert workspace.session.effective_base_tag("image")==(
            anchor.id,"image","none",
        )
        assert page.tags.effective_base_tag(
            member,workspace.session,
        )==(anchor.id,"image","inherited")

        page._activate_review_view("missing_relationships"); app.processEvents()
        assert "Image" not in [
            workspace.session.path_label(record.category)
            for record in workspace.session.all_tags()
            if record.id in workspace._review_filter_tag_ids
        ]
    finally:
        page.close(); app.processEvents()


def test_tag_encyclopedia_uses_canonical_semantics_for_search_and_health(
    monkeypatch,tmp_path,
):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from core.knowledge_relationships import (
        ENTAILMENT,SPECIFICITY,KnowledgeRelationship,RelationshipEndpoint,
    )

    app=QApplication.instance() or QApplication([])
    page,_,_=_knowledge_page(monkeypatch,tmp_path,tag_count=5)
    page.show(); app.processEvents()
    try:
        active=page.tags.find("workbench tag 0001")
        disabled=page.tags.find("workbench tag 0000")
        parent=page.tags.find("workbench tag 0002")
        implied=page.tags.find("workbench tag 0003")
        stale=page.tags.find("workbench tag 0004")
        active.parent_id=None; active.implies=[stale.id]
        disabled.parent_id=stale.id

        relationships=(
            KnowledgeRelationship(
                id="specificity.encyclopedia_active",kind=SPECIFICITY,
                endpoints=(
                    RelationshipEndpoint("tag",active.id,active.display),
                    RelationshipEndpoint("tag",parent.id,parent.display),
                ),layer="user",
            ),
            KnowledgeRelationship(
                id="entailment.encyclopedia_active",kind=ENTAILMENT,
                endpoints=(
                    RelationshipEndpoint("tag",active.id,active.display),
                    RelationshipEndpoint("tag",implied.id,implied.display),
                ),layer="user",
            ),
            KnowledgeRelationship(
                id="specificity.encyclopedia_disabled",kind=SPECIFICITY,
                endpoints=(
                    RelationshipEndpoint("tag",disabled.id,disabled.display),
                    RelationshipEndpoint("tag",stale.id,stale.display),
                ),layer="user",disabled=True,
            ),
        )
        relationship_path=tmp_path/"user"/"relationships.json"
        relationship_path.parent.mkdir(parents=True,exist_ok=True)
        relationship_path.write_text(json.dumps({
            "schema_version":1,
            "relationships":[item.to_dict() for item in relationships],
        }),encoding="utf-8")
        page._reload_tag_semantic_relationships(); page._tag_view_cache=None

        assert page.tags.effective_semantic_ids(active)==(
            parent.id,(implied.id,),
        )
        assert page.tags.effective_parent_id(disabled)==""

        workspace=page.category_workspace
        for record_id in (active.id,disabled.id):
            workspace.session._state.tags[record_id].category="image"
        image=workspace.session._state.categories["image"]
        image.parent_id=None; image.base_tag_id=""; image.base_tag_policy="none"
        missing=page._review_view_sets()["missing_relationships"]
        assert active.id not in missing
        assert disabled.id in missing

        for query in (parent.id,implied.id):
            page.tag_search.setText(query); page.refresh_tags(); app.processEvents()
            assert page.tag_model.total_count==1
            assert page.tag_model.stable_id(page.tag_model.index(0,0))==active.id

        page.tag_search.setText(stale.id); page.refresh_tags(); app.processEvents()
        assert page.tag_model.total_count==0
    finally:
        page.close(); app.processEvents()


def test_new_tag_dialog_is_compact_then_transitions_to_saved_identity(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication,QDialog,QDialogButtonBox,QPushButton
    from core import TagDatabase
    from PySide6.QtTest import QTest
    import time

    app=QApplication.instance() or QApplication([]); page,tag_path,_=_knowledge_page(monkeypatch,tmp_path,tag_count=2); page.show(); app.processEvents()
    target=page.categories.find_id_by_label("Composition"); observed={}
    previous=page.tags.find("workbench tag 0000")
    page.tag_search.setText(previous.display); page._tag_search_timer.stop()
    page.refresh_tags(); app.processEvents()
    def exercise(dialog):
        buttons=dialog.findChild(QDialogButtonBox)
        create=next(button for button in buttons.findChildren(QPushButton) if button.text()=="Create SDXL Tag")
        cancel=buttons.button(QDialogButtonBox.Cancel)
        observed.update(
            initial_title=dialog.windowTitle(),gallery_hidden=page.tag_gallery.isHidden(),
            tab_bar_hidden=page.tag_editor_tabs.tabBar().isHidden(),
            internal_create_hidden=page.tag_create_button.isHidden(),cancel_text=cancel.text(),
        )
        create.click(); app.processEvents()
        deadline=time.perf_counter()+10.0
        while page._tag_save_task is not None and time.perf_counter()<deadline:
            QTest.qWait(10); app.processEvents()
        assert page._tag_save_task is None, "Tag creation did not finish"
        assert page.tag_search.text()==previous.display
        observed.update(
            saved_title=dialog.windowTitle(),gallery_visible=not page.tag_gallery.isHidden(),
            tab_bar_visible=not page.tag_editor_tabs.tabBar().isHidden(),
            create_hidden=create.isHidden(),close_text=cancel.text(),status=page.tag_save_status.text(),
            saved_name=page.tag_name.text(),saved_category=page._selected_category_id(),
            appearance_tag_id=page.tag_appearance_editor.tag_id,
            appearance_name=page.tag_appearance_editor.preview_chip.value,
            created_hidden_by_filter=not page.tag_model.index_for_id(page.current_tag_id).isValid(),
        )
        return QDialog.Accepted
    monkeypatch.setattr(QDialog,"exec",exercise)
    try:
        page._new_tag_in_category(target,"compact creation example")
        status=observed.pop("status")
        assert status.startswith(
            "SDXL Tag created. Future changes save automatically."
        )
        assert "No optional image or file update is pending" in status
        assert observed=={
            "initial_title":"New SDXL Tag — compact creation example",
            "gallery_hidden":True,"tab_bar_hidden":True,"internal_create_hidden":True,
            "cancel_text":"Cancel","saved_title":"SDXL Tag — compact creation example",
            "gallery_visible":True,"tab_bar_visible":True,"create_hidden":True,
            "close_text":"Close",
            "saved_name":"compact creation example","saved_category":target,
            "appearance_tag_id":page.current_tag_id,
            "appearance_name":"compact creation example","created_hidden_by_filter":True,
        }
        saved=TagDatabase(tag_path).find("compact creation example")
        assert saved is not None and saved.category==target
        assert page.current_tag_id==saved.id
        assert TagDatabase(tag_path).find(previous.display).id==previous.id

        page.new_tag(); page._fill_category_combo(page.tag_category,"character_identity"); page._refresh_tag_semantic_role(); app.processEvents()
        assert not page.tag_creation_role_help.isHidden()
        assert "Automatic setup" in page.tag_creation_role_help.text()
        assert "no image fact is assigned" in page.tag_creation_role_help.text()
    finally:
        page.close(); app.processEvents()


def test_new_character_identity_tag_can_link_existing_typed_character(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication,QDialog,QDialogButtonBox,QPushButton
    from core import CharacterDatabase,TagDatabase

    app=QApplication.instance() or QApplication([]); page,tag_path,module=_knowledge_page(monkeypatch,tmp_path,tag_count=2); page.show(); app.processEvents()
    page._confirm_alias_additions=lambda *_args,**_kwargs:True
    source=page.characters.add_series("Fate")
    character=page.characters.add_character(
        "Artoria Pendragon",series_id=source.id,aliases=["Saber"],
    )
    target=page.categories.find_id_by_label("Character Identity")
    observed={}
    def exercise(dialog):
        buttons=dialog.findChild(QDialogButtonBox)
        create=next(button for button in buttons.findChildren(QPushButton) if button.text()=="Create SDXL Tag")
        observed["group_visible"]=not page.tag_character_creation_group.isHidden()
        observed["default_outcome"]=page.tag_character_creation_action.currentData()
        page.tag_character_creation_action.setCurrentIndex(
            page.tag_character_creation_action.findData("link_existing")
        )
        page.tag_character_creation_existing.setCurrentIndex(
            page.tag_character_creation_existing.findData(character.id)
        )
        app.processEvents()
        observed["candidate_text"]=page.tag_character_creation_existing.currentText()
        observed["status"]=page.tag_character_creation_status.text()
        observed["button_text"]=create.text()
        observed["alias_text"]=page.tag_character_creation_alias.text()
        page.tag_character_creation_alias.setChecked(True)
        create.click(); app.processEvents()
        return QDialog.Accepted
    monkeypatch.setattr(QDialog,"exec",exercise)
    try:
        page._new_tag_in_category(target,"saber alter")
        assert observed=={
            "group_visible":True,
            "default_outcome":"automatic",
            "candidate_text":"Artoria Pendragon (Saber) — Fate — available to link",
            "status":"“Artoria Pendragon” (Fate) will receive the new Tag as its reviewed stable identity link.",
            "button_text":"Create Tag and Link Character",
            "alias_text":"Add alias “Artoria Pendragon from Fate”",
        }
        saved_tag=TagDatabase(tag_path).find("saber alter")
        assert saved_tag is not None
        assert saved_tag.aliases==[]
        assert "Artoria Pendragon from Fate" in (
            page._tag_alias_service.effective_for_tag(saved_tag.id).aliases
        )
        from core.relationship_store import RelationshipStore
        assert any(
            relationship.kind=="identity_alias"
            and not relationship.disabled
            and relationship.target_endpoints[0].id==saved_tag.id
            for relationship in RelationshipStore(
                module.RELATIONSHIPS_PATH
            ).relationships.values()
        )
        saved_database=CharacterDatabase(tmp_path/"user")
        saved_character=saved_database.characters[character.id]
        assert saved_character.knowledge_tag["status"]=="reviewed"
        assert saved_character.knowledge_tag["tag_id"]==saved_tag.id
        assert saved_character.knowledge_tag["basis"]=="manual_review"
        assert saved_database.entity_tag_id("character",character.id)==saved_tag.id
        notice=page.downstream_updates.load()
        assert notice.stable_ids==(saved_tag.id,)
        assert notice.source_names==("Artoria Pendragon from Fate",)
    finally:
        page.close(); app.processEvents()


def test_new_character_identity_tag_can_continue_to_character_record_creation(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication,QDialog,QDialogButtonBox,QPushButton
    from core import CharacterDatabase,TagDatabase
    from qt_app.character_record_editor import CharacterRecordEditorDialog

    app=QApplication.instance() or QApplication([]); page,tag_path,_=_knowledge_page(monkeypatch,tmp_path,tag_count=2); page.show(); app.processEvents()
    target=page.categories.find_id_by_label("Character Identity"); observed={"nested":0}
    def exercise(dialog):
        if isinstance(dialog,CharacterRecordEditorDialog):
            observed["nested"]+=1
            observed["prefilled_name"]=dialog.name.text()
            observed["nested_title"]=dialog.windowTitle()
            dialog.create_button.click(); app.processEvents()
            return QDialog.Accepted
        buttons=dialog.findChild(QDialogButtonBox)
        create=next(button for button in buttons.findChildren(QPushButton) if button.text()=="Create SDXL Tag")
        page.tag_character_creation_action.setCurrentIndex(
            page.tag_character_creation_action.findData("create_record")
        )
        app.processEvents()
        observed["button_text"]=create.text()
        observed["status"]=page.tag_character_creation_status.text()
        create.click(); app.processEvents()
        return QDialog.Accepted
    monkeypatch.setattr(QDialog,"exec",exercise)
    try:
        page._new_tag_in_category(target,"new reviewed character")
        saved_tag=TagDatabase(tag_path).find("new reviewed character")
        saved_characters=CharacterDatabase(tmp_path/"user")
        created=saved_characters.find_character("new reviewed character")
        assert saved_tag is not None and created is not None
        assert created.knowledge_tag["tag_id"]==saved_tag.id
        assert created.knowledge_tag["status"]=="reviewed"
        assert observed["nested"]==1
        assert observed["prefilled_name"]=="new reviewed character"
        assert observed["nested_title"]=="Create Character for SDXL Tag — new reviewed character"
        assert observed["button_text"]=="Create Tag and Continue"
        assert "separate Create Character Record editor" in observed["status"]
    finally:
        page.close(); app.processEvents()


@pytest.mark.parametrize("automatic",[True,False])
def test_new_character_identity_tag_returns_once_to_originating_image(monkeypatch,tmp_path,automatic):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication,QDialog,QDialogButtonBox,QPushButton,QWidget
    from core import TagDatabase

    class SourceEditor(QWidget):
        def __init__(self):
            super().__init__(); self.completed=[]; self.refreshes=0
        def complete_system_tag_creation(self,stable_id):
            self.completed.append(stable_id)
            self.refresh_system_knowledge()
            return True
        def refresh_system_knowledge(self):
            self.refreshes+=1

    app=QApplication.instance() or QApplication([]); page,tag_path,_=_knowledge_page(monkeypatch,tmp_path,tag_count=2); page.show(); app.processEvents()
    source_editor=SourceEditor(); target=page.categories.find_id_by_label("Character Identity")
    observed={}
    def exercise(dialog):
        page.tag_name.setText("originating image character")
        page._fill_category_combo(page.tag_category,target)
        page.tag_character_creation_action.setCurrentIndex(page.tag_character_creation_action.findData("automatic" if automatic else "tag_only"))
        buttons=dialog.findChild(QDialogButtonBox)
        create=next(button for button in buttons.findChildren(QPushButton) if button.text()=="Create SDXL Tag")
        create.click(); app.processEvents()
        observed["status"]=page.tag_save_status.text()
        observed["result"]=dialog.result()
        return QDialog.Accepted
    monkeypatch.setattr(QDialog,"exec",exercise)
    try:
        page.create_tag_from_image("",source_editor)
        saved=TagDatabase(tag_path).find("originating image character")
        assert saved is not None
        assert source_editor.completed==[saved.id]
        assert bool(page.characters.characters)==automatic
        assert source_editor.refreshes>=1
        assert observed["status"].startswith("SDXL Tag created and staged on the originating image.")
        assert observed["result"]==QDialog.Accepted
    finally:
        source_editor.close(); page.close(); app.processEvents()


def test_cancelling_character_record_creation_keeps_verified_tag_only(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication,QDialog,QDialogButtonBox,QPushButton
    from core import CharacterDatabase,TagDatabase
    from qt_app.character_record_editor import CharacterRecordEditorDialog

    app=QApplication.instance() or QApplication([]); page,tag_path,_=_knowledge_page(monkeypatch,tmp_path,tag_count=2); page.show(); app.processEvents()
    target=page.categories.find_id_by_label("Character Identity"); observed={}
    def exercise(dialog):
        if isinstance(dialog,CharacterRecordEditorDialog):
            return QDialog.Rejected
        buttons=dialog.findChild(QDialogButtonBox)
        create=next(button for button in buttons.findChildren(QPushButton) if button.text()=="Create SDXL Tag")
        page.tag_character_creation_action.setCurrentIndex(
            page.tag_character_creation_action.findData("create_record")
        )
        create.click(); app.processEvents(); observed["status"]=page.tag_save_status.text()
        return QDialog.Accepted
    monkeypatch.setattr(QDialog,"exec",exercise)
    try:
        page._new_tag_in_category(target,"tag only after cancel")
        assert TagDatabase(tag_path).find("tag only after cancel") is not None
        assert CharacterDatabase(tmp_path/"user").find_character("tag only after cancel") is None
        assert "creation was cancelled" in observed["status"]
        assert "remains reusable without a typed character link" in observed["status"]
    finally:
        page.close(); app.processEvents()


def test_new_character_identity_tag_rejects_second_link_for_owned_character(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication,QDialog,QDialogButtonBox,QPushButton
    from core import TagDatabase

    app=QApplication.instance() or QApplication([]); page,tag_path,_=_knowledge_page(monkeypatch,tmp_path,tag_count=2); page.show(); app.processEvents()
    target=page.categories.find_id_by_label("Character Identity")
    existing_tag=page.tags.add_known_tag("existing character tag",category=target); page.tags.save()
    character=page.characters.add_character(
        "Owned Character",knowledge_tag={
            "tag_id":existing_tag.id,"status":"reviewed","basis":"manual_review",
        },
    )
    def exercise(dialog):
        buttons=dialog.findChild(QDialogButtonBox)
        create=next(button for button in buttons.findChildren(QPushButton) if button.text()=="Create SDXL Tag")
        page.tag_character_creation_action.setCurrentIndex(
            page.tag_character_creation_action.findData("link_existing")
        )
        page.tag_character_creation_existing.setCurrentIndex(
            page.tag_character_creation_existing.findData(character.id)
        )
        app.processEvents(); create.click(); app.processEvents()
        assert "already linked" in page.tag_save_status.text()
        return QDialog.Rejected
    monkeypatch.setattr(QDialog,"exec",exercise)
    try:
        page._new_tag_in_category(target,"must not be created")
        assert TagDatabase(tag_path).find("must not be created") is None
    finally:
        page.close(); app.processEvents()


def test_character_identity_creation_picker_is_bounded_at_current_scale(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from core.character_database import CharacterRecord

    app=QApplication.instance() or QApplication([]); page,_,_=_knowledge_page(monkeypatch,tmp_path,tag_count=2); page.show(); app.processEvents()
    page.characters.characters={
        f"character_{index:04d}":CharacterRecord(
            id=f"character_{index:04d}",name=f"Character {index:04d}",
            aliases=[f"Alias {index:04d}"],
        )
        for index in range(3_000)
    }
    target=page.categories.find_id_by_label("Character Identity")
    try:
        page.new_tag(); page.tag_name.setText("new scalable character")
        started=time.perf_counter(); page._fill_category_combo(page.tag_category,target); app.processEvents()
        initial_elapsed=time.perf_counter()-started
        assert page.tag_character_creation_existing.count()==3_001
        assert page.tag_character_creation_existing.maxVisibleItems()==12
        signature=page._tag_character_choices_signature
        started=time.perf_counter(); page.tag_name.setText("renamed scalable character"); app.processEvents()
        rename_elapsed=time.perf_counter()-started
        assert page._tag_character_choices_signature is signature
        assert initial_elapsed<1.5 and rename_elapsed<0.2
    finally:
        page.close(); app.processEvents()


def test_tag_editor_can_discard_invalid_details_and_close(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication,QDialog,QDialogButtonBox,QMessageBox,QPushButton
    from core import TagDatabase

    app=QApplication.instance() or QApplication([]); page,tag_path,_=_knowledge_page(monkeypatch,tmp_path,tag_count=2); page.show(); app.processEvents()
    target=page.categories.find_id_by_label("Composition")
    previous=page.tags.find("workbench tag 0000"); questions=[]
    page.tag_search.setText(previous.display); page.refresh_tags(); app.processEvents()
    identity_reviews=[]
    def review_identity(*args,**kwargs):
        identity_reviews.append((args,kwargs))
        return "cancel"
    monkeypatch.setattr(page,"_review_alias_collision",review_identity)
    def question(*args):
        questions.append((args[1],args[2])); return QMessageBox.Yes
    monkeypatch.setattr(QMessageBox,"question",question)
    def exercise(dialog):
        buttons=dialog.findChild(QDialogButtonBox)
        create=next(button for button in buttons.findChildren(QPushButton) if button.text()=="Create SDXL Tag")
        close=buttons.button(QDialogButtonBox.Cancel)
        create.click(); app.processEvents()
        created_id=page.current_tag_id
        page.tag_name.setText(previous.display); page._queue_tag_name_save()
        next(button for button in buttons.findChildren(QPushButton) if button.text()=="Save Tag").click(); app.processEvents()
        assert page._tag_save_pending
        assert not page._tag_dialog_status.isHidden()
        assert "already identifies another stable SDXL Tag" in page._tag_dialog_status.text()
        assert identity_reviews==[]
        close.click(); app.processEvents()
        assert page.current_tag_id==created_id
        assert page.tag_name.text()=="discard recovery example"
        assert page.tag_appearance_editor.tag_id==created_id
        assert page.tag_appearance_editor.preview_chip.value=="discard recovery example"
        assert not page._tag_save_pending
        return QDialog.Rejected
    monkeypatch.setattr(QDialog,"exec",exercise)
    try:
        page._new_tag_in_category(target,"discard recovery example")
        saved=TagDatabase(tag_path)
        created=saved.find("discard recovery example")
        assert created is not None and created.category==target
        assert saved.find(previous.display).id==previous.id
        assert questions and questions[-1][0]=="Discard unsaved Tag Details?"
        assert "last successfully saved System Knowledge record" in questions[-1][1]
        assert identity_reviews==[]
    finally:
        page.close(); app.processEvents()


def test_explicit_duplicate_tag_name_retains_identity_review(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication,QMessageBox
    from core import TagDatabase

    app=QApplication.instance() or QApplication([])
    page,tag_path,_=_knowledge_page(monkeypatch,tmp_path,tag_count=2)
    records=sorted(page.tags.tags.values(),key=lambda record:record.display)
    current,existing=records
    reviews=[]
    monkeypatch.setattr(
        page,"_review_alias_collision",
        lambda name,record,owner_ids,**kwargs:
            reviews.append((name,record.id,owner_ids,kwargs)) or "cancel",
    )
    monkeypatch.setattr(QMessageBox,"warning",lambda *_args:QMessageBox.Ok)
    page.show(); app.processEvents()
    try:
        page.show_tag(page.tag_model.index_for_id(current.id)); app.processEvents()
        page.tag_name.setText(existing.display)

        assert not page.save_tag()
        assert reviews==[(
            existing.display,current.id,(existing.id,),{"movable":False},
        )]
        saved=TagDatabase(tag_path)
        assert saved.tags[current.id].display==current.display
        assert saved.tags[existing.id].display==existing.display
    finally:
        page._tag_save_pending=False; page.close(); app.processEvents()


def test_tag_encyclopedia_back_forward_restores_query_filter_and_stable_selection(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication

    app=QApplication.instance() or QApplication([]); page,_,_=_knowledge_page(monkeypatch,tmp_path,tag_count=8); page.show(); app.processEvents()
    try:
        workspace=page.category_workspace; image_id=page.categories.find_id_by_label("Image"); body_id=page.categories.find_id_by_label("Body")
        tag=next(record for record in workspace.session.all_tags() if record.category==image_id)
        page._restoring_context=True
        page.knowledge_search.setText(tag.display); page._refresh_review_views()
        workspace.restore_navigation_context(("category",image_id),(tag.id,))
        page._restoring_context=False; page._navigation_history=[]; page._navigation_index=-1; page._record_navigation_context()
        first=page._capture_navigation_context()
        assert first.query==tag.display and first.selected_id==image_id and first.membership_tag_ids==(tag.id,)

        page._restoring_context=True
        page.knowledge_search.clear(); page.knowledge_review_view.setCurrentIndex(page.knowledge_review_view.findData("missing_relationships"))
        page._refresh_review_views(); workspace.restore_navigation_context(("category",body_id),())
        page._restoring_context=False; page._record_navigation_context()
        second=page._capture_navigation_context()
        assert second.review_view_id=="missing_relationships" and second.selected_id==body_id
        assert page.knowledge_back_button.isEnabled() and not page.knowledge_forward_button.isEnabled()

        page.knowledge_back_button.click(); app.processEvents()
        assert page.knowledge_search.text()==first.query and page.category_workspace.selected_key==("category",image_id)
        assert tuple(record.id for record in workspace._membership_records())==(tag.id,)
        assert page.knowledge_forward_button.isEnabled()
        page.knowledge_forward_button.click(); app.processEvents()
        assert page.knowledge_search.text()==second.query and page.knowledge_review_view.currentData()=="missing_relationships"
        assert page.category_workspace.selected_key==("category",body_id)
    finally:
        page.close(); app.processEvents()


def test_saved_review_view_round_trips_through_machine_local_ui_settings(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtCore import QSettings
    from PySide6.QtWidgets import QApplication,QInputDialog

    app=QApplication.instance() or QApplication([]); settings=QSettings(str(tmp_path/"qt_ui.ini"),QSettings.IniFormat)
    page,_,_=_knowledge_page(monkeypatch,tmp_path,tag_count=8,ui_settings=settings); page.show(); app.processEvents()
    try:
        query="workbench tag 0003"; page.knowledge_search.setText(query)
        page.knowledge_review_view.setCurrentIndex(page.knowledge_review_view.findData("missing_relationships"))
        monkeypatch.setattr(QInputDialog,"getText",lambda *args:("Relationship follow-up",True))
        page._save_current_view(); saved_id=str(page.knowledge_review_view.currentData())
        assert saved_id.startswith("saved:") and page.knowledge_review_view.currentText()=="Saved: Relationship follow-up"
        payload=json.loads(str(settings.value("tag_encyclopedia/saved_views")))
        assert payload[0]["query"]==query and payload[0]["review_view"]=="missing_relationships"

        page.knowledge_review_view.setCurrentIndex(page.knowledge_review_view.findData("all")); page.knowledge_search.clear()
        page.knowledge_review_view.setCurrentIndex(page.knowledge_review_view.findData(saved_id)); app.processEvents()
        assert page.knowledge_search.text()==query and page.category_workspace._review_filter_id=="missing_relationships"
        page._populate_history_menu()
        assert page.knowledge_recent_menu.actions()
    finally:
        page.close(); app.processEvents()

    restored,_,_=_knowledge_page(monkeypatch,tmp_path,tag_count=8,ui_settings=settings); restored.show(); app.processEvents()
    try:
        assert restored.knowledge_review_view.findData(saved_id)>=0
        assert restored.knowledge_review_view.currentData()==saved_id and restored.knowledge_search.text()==query
    finally:
        restored.close(); app.processEvents()


def test_automation_rules_owns_read_only_diagnostic_image_conflicts(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from core import EventBus,TagDatabase
    import qt_app.automation_page as automation_module

    app=QApplication.instance() or QApplication([])
    monkeypatch.setattr(automation_module,"USER_DATA_DIR",tmp_path/"user")
    knowledge=TagDatabase(tmp_path/"tags.json"); knowledge.add_known_tag("example tag",category="image"); knowledge.save()
    from core import AppSettings
    state=SimpleNamespace(knowledge=knowledge,dataset=SimpleNamespace(images=[]),events=EventBus(),settings=AppSettings())
    page=automation_module.AutomationPage(state); page.show(); app.processEvents()
    try:
        assert page.diagnostic_conflict_tree.topLevelItemCount()>0
        item=page.diagnostic_conflict_tree.topLevelItem(0)
        assert item.text(0) and item.text(1) and item.text(2)
        assert "Image facts stay unchanged" in item.toolTip(0)
    finally:
        page.close(); app.processEvents()


def test_categories_and_tags_opens_reviewed_character_link_workflow(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication

    app=QApplication.instance() or QApplication([]); page,_,module=_knowledge_page(monkeypatch,tmp_path,tag_count=2); page.show(); app.processEvents()
    try:
        page.tags.add_known_tag("Example Hero",category="character_identity")
        page.characters.add_character("Example Hero")
        captured={}
        class Preview:
            def __init__(self,bridge,tags,characters,categories=None,parent=None):
                self.applied=False; captured.update(bridge=bridge,tags=tags,characters=characters,categories=categories,parent=parent)
            def exec(self):captured["opened"]=True
        monkeypatch.setattr(module,"CharacterTagBridgeDialog",Preview)
        page.review_character_links_action.trigger(); app.processEvents()
        assert captured["opened"] and captured["parent"] is page
        report=captured["bridge"].report()
        assert report.ready_count==1 and report.linked_character_count==0
        assert report.needs_review_count==0
        assert page.knowledge_more_button.menu() is not None
    finally:
        page.close(); app.processEvents()


def test_tag_details_show_reviewed_typed_character_and_outfit_relationships(monkeypatch,tmp_path,qt_test_scope):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtCore import QItemSelectionModel,Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication,QGroupBox,QSizePolicy,QTabWidget

    app=QApplication.instance() or QApplication([]); page,_,module=_knowledge_page(monkeypatch,tmp_path,tag_count=2)
    qt_test_scope.show(page); app.processEvents()
    suggested=[]
    page.suggest_generation_setup_requested.connect(lambda kind,record_id:suggested.append((kind,record_id)))
    try:
        tag=page.tags.add_known_tag("Example Hero",category="character_identity")
        source_tag=page.tags.add_known_tag("Example Work",category="copyright_series")
        outfit_tag=page.tags.add_known_tag("Winter Outfit",category="character_outfit")
        page.tags.save()
        source=page.characters.add_series(
            "Local Work Record",knowledge_tag={"tag_id":source_tag.id,"status":"reviewed"},
        )
        hero=page.characters.add_character(
            "Local Hero Record",series_id=source.id,aliases=["Hero Alias"],plain_language=["calm hero"],
            knowledge_tag={"tag_id":tag.id,"status":"reviewed","basis":"preferred_name"},
        )
        outfit=page.characters.add_outfit(
            "Local Winter Record",character_ids=[hero.id],series_id=source.id,aliases=["Snow Clothes"],
            knowledge_tag={"tag_id":outfit_tag.id,"status":"reviewed"},
        )
        page.refresh_tags(); index=page.tag_model.index_for_id(tag.id); assert index.isValid(); selection=page.tag_list.selectionModel(); selection.clearSelection(); selection.select(index,QItemSelectionModel.Select|QItemSelectionModel.Rows); selection.setCurrentIndex(index,QItemSelectionModel.NoUpdate); page.show_tag(index); app.processEvents()

        assert page.tag_editor_tabs.isTabVisible(page.tag_identity_tab_index)
        assert page.tag_identity_tree.topLevelItemCount()==1
        assert not page.tag_identity_tree_group.isHidden()
        page.tag_editor_tabs.setCurrentIndex(page.tag_identity_tab_index); app.processEvents()
        assert not page.tag_identity_suggest_setup.isHidden()
        page.tag_identity_suggest_setup.click()
        assert suggested==[("character",hero.id)]
        character_item=page.tag_identity_tree.topLevelItem(0)
        assert character_item.text(0)=="Character" and character_item.text(1)=="Example Hero"
        assert character_item.text(2)=="Example Work" and "1 descriptions" in character_item.text(3)
        assert character_item.childCount()==1 and character_item.child(0).text(1)=="Winter Outfit"
        assert "Aliases: Hero Alias" in page.tag_identity_details.toPlainText() and "Descriptions: calm hero" in page.tag_identity_details.toPlainText()
        assert page.tag_identity_inline_editor is not None
        assert page.tag_identity_inline_editor.kind=="character"
        assert page.tag_identity_inline_editor.record_id==hero.id
        assert page.tag_identity_inline_editor.embedded
        assert page.tag_identity_inline_editor.name.isHidden()
        assert page.tag_identity_inline_editor.aliases.isHidden()
        assert page.tag_identity_inline_editor.tabs is None
        assert not page.tag_identity_inline_editor.findChildren(QTabWidget)
        assert page.tag_identity_inline_editor.sizePolicy().verticalPolicy()==QSizePolicy.Maximum
        character_sections=page.tag_identity_inline_editor.findChildren(
            QGroupBox,options=Qt.FindDirectChildrenOnly,
        )
        assert [group.title() for group in character_sections]==[
            "Character details","Relationships","Reusable knowledge and references",
        ]
        assert all(group.sizePolicy().verticalPolicy()==QSizePolicy.Maximum for group in character_sections)
        assert all(group.sizeHint().height()<500 for group in character_sections)
        assert not hasattr(page,"tag_identity_edit")
        assert not hasattr(page,"tag_identity_references")
        assert page.tag_gallery.parentWidget() is page.tag_basics_tab

        source_index=page.tag_model.index_for_id(source_tag.id); assert source_index.isValid()
        selection.clearSelection(); selection.select(source_index,QItemSelectionModel.Select|QItemSelectionModel.Rows)
        selection.setCurrentIndex(source_index,QItemSelectionModel.NoUpdate); page.show_tag(source_index); app.processEvents()
        source_item=page.tag_identity_tree.topLevelItem(0)
        assert page.tag_identity_suggest_setup.isHidden()
        assert source_item.text(0)=="Character Source" and source_item.text(1)=="Example Work"
        assert source_item.childCount()==2
        assert "Characters from this source: Example Hero" in page.tag_identity_details.toPlainText()
        assert page.tag_identity_inline_editor.kind=="series"
        assert page.tag_identity_inline_editor.record_id==source.id
        assert page.tag_identity_inline_editor.tabs is None
        assert [group.title() for group in page.tag_identity_inline_editor.findChildren(
            QGroupBox,options=Qt.FindDirectChildrenOnly,
        )]==["Character Source details"]

        outfit_index=page.tag_model.index_for_id(outfit_tag.id); assert outfit_index.isValid()
        selection.clearSelection(); selection.select(outfit_index,QItemSelectionModel.Select|QItemSelectionModel.Rows)
        selection.setCurrentIndex(outfit_index,QItemSelectionModel.NoUpdate); page.show_tag(outfit_index); app.processEvents()
        outfit_item=page.tag_identity_tree.topLevelItem(0)
        assert not page.tag_identity_suggest_setup.isHidden()
        page.tag_identity_suggest_setup.click()
        assert suggested==[("character",hero.id),("outfit",outfit.id)]
        assert outfit_item.text(0)=="Outfit" and outfit_item.text(1)=="Winter Outfit"
        assert outfit_item.childCount()==1 and outfit_item.child(0).text(1)=="Example Hero"
        inline=page.tag_identity_inline_editor
        assert inline is not None and inline.kind=="outfit" and inline.record_id==outfit.id
        assert inline.source_tags.values()==(source_tag.id,)
        assert inline.characters.values()==(tag.id,)
        assert inline.name.isHidden() and inline.aliases.isHidden()
        assert inline.tabs is None
        assert [group.title() for group in inline.findChildren(
            QGroupBox,options=Qt.FindDirectChildrenOnly,
        )]==[
            "Relationships","Notes",
        ]
    finally:
        page.close(); app.processEvents()


def test_tag_details_uses_canonical_entity_tag_without_inline_projection(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtCore import QItemSelectionModel
    from PySide6.QtWidgets import QApplication
    from core.entity_tag_relationships import EntityTagChange,stage_entity_tag_changes

    app=QApplication.instance() or QApplication([]); page,_,_module=_knowledge_page(monkeypatch,tmp_path,tag_count=2); page.show(); app.processEvents()
    try:
        tag=page.tags.add_known_tag("Canonical Hero",category="character_identity")
        page.tags.save()
        character=page.characters.add_character("Typed Hero")
        payload,_relationship_ids=stage_entity_tag_changes(
            page.characters.default_relationship_path,
            page.characters.relationship_path,
            (EntityTagChange(
                "character",character.id,tag.id,character.name,tag.display,
                source="test_review",basis="manual_review",
            ),),
        )
        page.characters.relationship_path.write_text(
            json.dumps(payload)+"\n",encoding="utf-8",
        )
        page.characters.load()
        assert page.characters.characters[character.id].knowledge_tag["tag_id"]==tag.id
        stored=json.loads(page.characters.characters_path.read_text(encoding="utf-8"))
        stored_character=next(
            item for item in stored["characters"] if item["id"]==character.id
        )
        assert "knowledge_tag" not in stored_character

        page.refresh_tags(); index=page.tag_model.index_for_id(tag.id); assert index.isValid()
        selection=page.tag_list.selectionModel(); selection.clearSelection()
        selection.select(index,QItemSelectionModel.Select|QItemSelectionModel.Rows)
        selection.setCurrentIndex(index,QItemSelectionModel.NoUpdate)
        page.show_tag(index); app.processEvents()

        assert page.tag_identity_tree.topLevelItemCount()==1
        item=page.tag_identity_tree.topLevelItem(0)
        assert item.text(0)=="Character" and item.text(1)==tag.display
        assert page.tag_identity_inline_editor is not None
        assert page.tag_identity_inline_editor.record_id==character.id
        assert page.tag_identity_inline_editor.tag_id==tag.id
    finally:
        page.close(); app.processEvents()


def test_category_chip_multi_selection_targets_exact_tags(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication

    app=QApplication.instance() or QApplication([]); page,_,module=_knowledge_page(monkeypatch,tmp_path,tag_count=5); page.show(); app.processEvents()
    try:
        workspace=page.category_workspace; workspace.search.clear(); workspace.selected_key=("category","image"); workspace._show_details(workspace.selected_key,refresh_examples=False); app.processEvents()
        chips=workspace.membership_chips._chips; assert len(chips)==4
        chips[0].selection_requested.emit(chips[0].value,Qt.NoModifier)
        chips[2].selection_requested.emit(chips[2].value,Qt.ControlModifier); app.processEvents()
        assert workspace.membership_chips.selected_values()==(chips[0].value,chips[2].value)
        expected=tuple(workspace._staged_tags().find(value).id for value in (chips[0].value,chips[2].value))
        from qt_app.tag_editor import decode_tag_drag_ids
        assert decode_tag_drag_ids(chips[0]._drag_mime_data(),workspace._staged_tags())==expected
        monkeypatch.setattr(module.QDialog,"exec",lambda _dialog:module.QDialog.Rejected)
        requested=[]; workspace.change_tags_category_requested.connect(requested.append); workspace._change_selected_membership_categories()
        assert requested==[expected]
        assert workspace._staged_tags().find(chips[1].value).id not in requested[0]
        assert "2 direct SDXL Tags selected" in workspace.status.text()
    finally:
        page.close(); app.processEvents()


def test_category_chip_selection_filters_context_examples_by_exact_selected_set(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication

    app=QApplication.instance() or QApplication([]); page,_,_=_knowledge_page(monkeypatch,tmp_path,tag_count=4)
    records=sorted((record for record in page.tags.tags.values() if record.category=="image"),key=lambda record:record.display)
    first,second,third=records
    class Index:
        @staticmethod
        def all_records():
            return [
                SimpleNamespace(path=str(tmp_path/"first.png"),tags=[first.display]),
                SimpleNamespace(path=str(tmp_path/"second.png"),tags=[second.display]),
                SimpleNamespace(path=str(tmp_path/"both.png"),tags=[first.display,second.display]),
                SimpleNamespace(path=str(tmp_path/"third.png"),tags=[third.display]),
                SimpleNamespace(path=str(tmp_path/"other.png"),tags=["outside tag"]),
            ]
    page.state.dataset.index=Index(); page.show(); app.processEvents()
    try:
        workspace=page.category_workspace; workspace.selected_key=("category","image"); workspace._show_details(workspace.selected_key); app.processEvents()
        assert set(workspace.gallery.cards)=={str(tmp_path/value) for value in ("first.png","second.png","both.png","third.png")}
        chips={chip.value:chip for chip in workspace.membership_chips._chips}
        chips[first.display].selection_requested.emit(first.display,Qt.NoModifier); app.processEvents()
        assert workspace.gallery.context_label.text()==f'Examples using “{first.display}”'
        assert set(workspace.gallery.cards)=={str(tmp_path/"first.png"),str(tmp_path/"both.png")}
        assert workspace.gallery.open_dataset.isVisible()
        opened=[]; workspace.show_dataset_tag.connect(opened.append); workspace.gallery.open_dataset_requested.emit()
        assert opened==[first.display]

        chips[second.display].selection_requested.emit(second.display,Qt.ControlModifier); app.processEvents()
        assert workspace.gallery.context_label.text()=="Examples using all 2 selected SDXL Tags"
        assert set(workspace.gallery.cards)=={str(tmp_path/"both.png")}
        assert not workspace.gallery.open_dataset.isVisible()
        workspace._examples_loaded((workspace._gallery_generation,("membership",(first.id,)),[str(tmp_path/"other.png")],"Stale selected examples"))
        assert set(workspace.gallery.cards)=={str(tmp_path/"both.png")}

        workspace.membership_chips._selected=[]; workspace.membership_chips._refresh_selection(); app.processEvents()
        assert workspace.gallery.context_label.text()=='Examples in “Image”'
        assert set(workspace.gallery.cards)=={str(tmp_path/value) for value in ("first.png","second.png","both.png","third.png")}
        assert not workspace.gallery.open_dataset.isVisible()
    finally:
        page.close(); app.processEvents()


def test_category_chip_lifecycle_actions_use_exact_multi_selection(monkeypatch,tmp_path):
    from dataclasses import replace
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication,QMenu,QMessageBox
    from core import TagDatabase

    app=QApplication.instance() or QApplication([]); page,tag_path,_=_knowledge_page(monkeypatch,tmp_path,tag_count=4)
    page.state.dataset.index=SimpleNamespace(evidence_snapshot_token=lambda:("synthetic",1,0),all_records=lambda:())
    page.show(); app.processEvents()
    try:
        workspace=page.category_workspace; workspace.selected_key=("category","image"); workspace._show_details(workspace.selected_key,refresh_examples=False); app.processEvents()
        chips=workspace.membership_chips._chips; assert len(chips)==3
        chips[0].selection_requested.emit(chips[0].value,Qt.NoModifier); chips[2].selection_requested.emit(chips[2].value,Qt.ControlModifier); app.processEvents()
        selected_ids=tuple(workspace._staged_tags().find(value).id for value in workspace.membership_chips.selected_values()); untouched=workspace._staged_tags().find(chips[1].value).id
        assert chips[0]._manage_selection_label()=="2 Selected Tags"
        menu=QMenu(); workspace._fill_actions_menu(menu); labels=[action.text() for action in menu.actions()]
        assert "Always Ignore 2 Selected Tags…" in labels
        assert "Remove 2 Selected Tags from System Knowledge…" in labels
        original_preview=workspace.session.preview_tag_removal
        canonical_ids=tuple(f"constraint.preview.{index}" for index in range(9))
        monkeypatch.setattr(
            workspace.session,
            "preview_tag_removal",
            lambda ids:replace(
                original_preview(ids),
                canonical_relationship_ids=canonical_ids,
                retired_relationship_ids=(canonical_ids[-1],),
            ),
        )
        questions=[]
        before=tag_path.read_bytes()
        monkeypatch.setattr(
            QMessageBox,"exec",
            lambda box:(questions.append((box.text(),box.detailedText())),QMessageBox.Yes)[1],
        )
        workspace._remove_selected_membership_tags(); app.processEvents()
        assert "constraint.preview.0" in questions[0][0]
        assert "1 more (open Details for every ID)" in questions[0][0]
        assert "constraint.preview.8 (will become disabled history)" in questions[0][1]
        assert not workspace.has_unsaved_changes() and all(stable_id not in workspace.session._state.tags for stable_id in selected_ids)
        assert untouched in workspace.session._state.tags and tag_path.read_bytes()!=before
        assert workspace.selected_key==("category","image")
        workspace._undo(); app.processEvents()
        assert all(stable_id in workspace.session._state.tags for stable_id in selected_ids)
        assert all(stable_id in TagDatabase(tag_path).tags for stable_id in selected_ids)
    finally:
        page.close(); app.processEvents()


def test_used_tag_can_be_explicitly_removed_from_all_images_and_system_knowledge(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from pathlib import Path
    from PySide6.QtWidgets import QApplication,QDialog,QMessageBox
    from core import TagDatabase

    import qt_app.category_workspace as category_module

    app=QApplication.instance() or QApplication([]); page,tag_path,_=_knowledge_page(monkeypatch,tmp_path,tag_count=3)
    record=page.tags.find("workbench tag 0000")
    image=tmp_path/"used.png"
    page.state.dataset.index=SimpleNamespace(evidence_snapshot_token=lambda:("synthetic",1,0),all_records=lambda:[SimpleNamespace(
        path=str(image),tags=[record.display],
        tag_sources={record.display:["Confirmed Image Knowledge"]},sidecar_exists=True,
    )])
    changed=[]

    class CompletedRemovalDialog:
        def __init__(self,*_args,**_kwargs):pass
        completed=True
        def exec(self):return QDialog.Accepted
        def changed_paths(self):return (Path(image),)

    def choose_remove_all(box):
        button=next(button for button in box.buttons() if button.text().startswith("Remove from All Images"))
        button.click()
        return 0

    monkeypatch.setattr(category_module.QMessageBox,"exec",choose_remove_all)
    monkeypatch.setattr(category_module,"ImageTagRemovalDialog",CompletedRemovalDialog)
    page.state.events.subscribe("image_data_changed",lambda **payload:changed.extend(payload.get("images",())))
    page.show(); app.processEvents()
    try:
        workspace=page.category_workspace
        workspace.selected_key=("category","image")
        workspace._show_details(workspace.selected_key,refresh_examples=False)
        workspace._remove_membership_tags((record.display,)); app.processEvents()

        assert record.id not in TagDatabase(tag_path).tags
        assert record.id in TagDatabase(tag_path).removed_tag_ids
        assert changed==[str(image)]
    finally:
        page.close(); app.processEvents()


def test_canonical_rename_offers_matching_image_update_handoff(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication

    app=QApplication.instance() or QApplication([]); page,_,knowledge_module=_knowledge_page(monkeypatch,tmp_path,tag_count=2)
    record=page.tags.find("workbench tag 0000")
    page.state.dataset.index=SimpleNamespace(evidence_snapshot_token=lambda:("synthetic",1,0),all_records=lambda:[SimpleNamespace(
        path=str(tmp_path/"rename.png"),tags=[record.display],
        tag_sources={record.display:["Confirmed Image Knowledge"]},sidecar_exists=True,
    )])
    events=[]
    page.state.events.subscribe("knowledge_changed",lambda **data:events.append(data))
    opened=[]
    page.open_dataset.connect(lambda function_id,scope:opened.append((function_id,scope)))
    rating_scopes=[]
    page.content_sensitivity_changed.connect(rating_scopes.append)
    alias_reviews=[]
    page._confirm_alias_additions=lambda owner,aliases,**kwargs:(
        alias_reviews.append((owner.id,tuple(aliases),kwargs)) or True
    )

    def choose_update(box):
        button=next(button for button in box.buttons() if button.text().startswith("Update All Images"))
        button.click()
        return 0

    monkeypatch.setattr(knowledge_module.QMessageBox,"exec",choose_update)
    page.show(); app.processEvents()
    try:
        page.show_tag(page.tag_model.index_for_id(record.id)); app.processEvents()
        page.tag_name.setText("renamed workbench tag")
        page._queue_tag_name_save()
        page.tag_name.editingFinished.emit(); app.processEvents()

        assert opened and opened[0][0]=="dataset.image_facts.update_matching"
        scope=opened[0][1]
        assert scope["stable_ids"]==(record.id,)
        assert scope["source_names"]==("workbench tag 0000",)
        assert scope["kind"]=="canonical_rename"
        assert rating_scopes==[]
        assert events==[{"dependency_kind":"tag_identity","complete":True,
                         "tag_ids":(record.id,),"images":(str(tmp_path/"rename.png"),)}]
        assert alias_reviews==[]  # Keeping the same identity's former name needs no new review.
        notice=page.downstream_updates.load()
        assert notice.active and notice.audit_state=="needs_audit"
        assert notice.stable_ids==(record.id,)
        assert notice.source_names==("workbench tag 0000",)
        assert notice.cached_possible_count==1
    finally:
        page.close(); app.processEvents()


def test_canonical_rename_offers_authoritative_audit_without_cached_match(
    monkeypatch,tmp_path,
):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from unittest.mock import Mock
    from PySide6.QtWidgets import QApplication

    app=QApplication.instance() or QApplication([])
    page,_,knowledge_module=_knowledge_page(monkeypatch,tmp_path,tag_count=2)
    record=page.tags.find("workbench tag 0000")
    page.state.dataset.index=SimpleNamespace(evidence_snapshot_token=lambda:("synthetic",1,0),all_records=lambda:[])
    source_editor=Mock()
    page._active_tag_source_editor=source_editor
    alias_reviews=[]
    page._confirm_alias_additions=lambda owner,aliases,**kwargs:(
        alias_reviews.append((owner.id,tuple(aliases),kwargs)) or True
    )
    opened=[]
    page.open_dataset.connect(
        lambda function_id,scope:opened.append((function_id,scope))
    )
    prompt_text=[]

    def choose_update(box):
        prompt_text.append(box.text())
        next(
            button for button in box.buttons()
            if button.text().startswith("Update All Images")
        ).click()
        return 0

    monkeypatch.setattr(knowledge_module.QMessageBox,"exec",choose_update)
    page.show(); app.processEvents()
    try:
        page.show_tag(page.tag_model.index_for_id(record.id)); app.processEvents()
        page.tag_name.setText("renamed workbench tag")
        page._queue_tag_name_save()
        page.tag_name.editingFinished.emit(); app.processEvents()

        assert "does not currently identify a matching image" in prompt_text[0]
        assert opened[0][0]=="dataset.image_facts.update_matching"
        assert opened[0][1]["stable_ids"]==(record.id,)
        assert opened[0][1]["source_names"]==("workbench tag 0000",)
        source_editor.refresh_system_knowledge.assert_called()
        assert alias_reviews==[]  # Keeping the same identity's former name needs no new review.
        notice=page.downstream_updates.load()
        assert notice.active and notice.cached_possible_count==0
    finally:
        page.close(); app.processEvents()


def test_canonical_rename_not_now_preserves_tag_context_without_navigation(
    monkeypatch,tmp_path,
):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from unittest.mock import Mock
    from PySide6.QtWidgets import QApplication
    from core import TagDatabase

    app=QApplication.instance() or QApplication([])
    page,tag_path,knowledge_module=_knowledge_page(
        monkeypatch,tmp_path,tag_count=2,
    )
    record=page.tags.find("workbench tag 0000")
    page.state.dataset.index=SimpleNamespace(evidence_snapshot_token=lambda:("synthetic",1,0),all_records=lambda:[])
    source_editor=Mock()
    page._active_tag_source_editor=source_editor
    page._confirm_alias_additions=lambda *_args,**_kwargs:True
    opened_dataset=[]; opened_automation=[]; prompts=[]
    page.open_dataset.connect(
        lambda function_id,scope:opened_dataset.append((function_id,scope))
    )
    page.open_automation.connect(
        lambda function_id,scope:opened_automation.append((function_id,scope))
    )

    def choose_not_now(box):
        prompts.append((box.windowTitle(),box.text()))
        not_now=next(
            button for button in box.buttons() if button.text()=="Not Now"
        )
        assert box.defaultButton() is not_now
        not_now.click()
        return 0

    monkeypatch.setattr(knowledge_module.QMessageBox,"exec",choose_not_now)
    page.show(); app.processEvents()
    try:
        page.show_tag(page.tag_model.index_for_id(record.id)); app.processEvents()
        page.tag_name.setText("renamed workbench tag")
        page._queue_tag_name_save()
        page.tag_name.editingFinished.emit(); app.processEvents()

        saved=TagDatabase(tag_path).tags[record.id]
        assert saved.display=="renamed workbench tag"
        assert page.current_tag_id==record.id
        assert page.tag_name.text()=="renamed workbench tag"
        assert page._active_tag_source_editor is source_editor
        source_editor.refresh_system_knowledge.assert_called()
        assert prompts and prompts[0][0]=="Update Tag name on images?"
        assert opened_dataset==[] and opened_automation==[]
        notice=page.downstream_updates.load()
        assert notice.active and notice.stable_ids==(record.id,)
        assert notice.cached_possible_count==0
    finally:
        page.close(); app.processEvents()


def test_unrelated_tag_edit_enqueues_no_rating_scope_but_sensitivity_edit_does(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication

    app=QApplication.instance() or QApplication([]); page,_,_=_knowledge_page(monkeypatch,tmp_path,tag_count=2)
    record=page.tags.find("workbench tag 0000"); scopes=[]
    page.content_sensitivity_changed.connect(scopes.append)
    page._confirm_alias_additions=lambda *_args,**_kwargs:True
    page.show(); app.processEvents()
    try:
        page.show_tag(page.tag_model.index_for_id(record.id)); app.processEvents()
        scopes.clear()
        page.tag_notes.setPlainText("Unrelated reviewed note")
        page._flush_tag_save(); app.processEvents()
        assert scopes==[]

        page.tag_sensitivity.setCurrentIndex(
            page.tag_sensitivity.findData("questionable")
        )
        page._save_tag_control_change(); app.processEvents()
        assert scopes==[{
            "tag_ids":(record.id,),
            "identity_groups":(),
        }]

        scopes.clear()
        page.tag_aliases.input.setText("reviewed rating alias")
        page.tag_aliases._add(); app.processEvents()
        assert scopes==[{
            "tag_ids":(record.id,),
            "identity_groups":((record.display,),),
        }]
    finally:
        page.close(); app.processEvents()


def test_sensitivity_only_save_avoids_broad_refresh_and_workspace_rebuild(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from unittest.mock import Mock
    from core import TagDatabase
    from PySide6.QtWidgets import QApplication
    from core.image_workflow_state import ImageWorkflowStateService

    app=QApplication.instance() or QApplication([])
    page,tag_path,_=_knowledge_page(monkeypatch,tmp_path,tag_count=2)
    record=page.tags.find("workbench tag 0000")
    events=[]; scopes=[]; workspace=[]
    page.state.events.subscribe("knowledge_changed",lambda **data:events.append(data))
    page.content_sensitivity_changed.connect(scopes.append)
    page.data_changed.connect(lambda:workspace.append(True))
    page.show(); app.processEvents()
    try:
        page.show_tag(page.tag_model.index_for_id(record.id)); app.processEvents()
        # First establish a reviewed rating, then reproduce the reported edit.
        page.tag_sensitivity.setCurrentIndex(page.tag_sensitivity.findData("questionable"))
        page._save_tag_control_change(); app.processEvents()
        service=ImageWorkflowStateService(knowledge=page.tags,categories=page.categories)
        context=service.context_fingerprint()
        events.clear(); scopes.clear(); workspace.clear()
        reload_workspace=Mock()
        monkeypatch.setattr(page.order_workspace,"reload_from_live",reload_workspace)
        import qt_app.knowledge_page as knowledge_module
        save=Mock(wraps=knowledge_module.save_tag_details)
        rebuild=Mock(wraps=page.tags._rebuild_lookup)
        monkeypatch.setattr(knowledge_module,"save_tag_details",save)
        monkeypatch.setattr(page.tags,"_rebuild_lookup",rebuild)
        page.tag_sensitivity.setCurrentIndex(page.tag_sensitivity.findData("sensitive"))
        page._save_tag_control_change(); app.processEvents()

        assert TagDatabase(tag_path).tags[record.id].content_sensitivity.minimum_rating=="sensitive", (page.tag_save_status.text(), page.current_tag_id, record.id, scopes, events, page.tag_sensitivity.currentData())
        assert scopes==[{"tag_ids":(record.id,),"identity_groups":()}]
        assert events==[] and workspace==[]
        reload_workspace.assert_not_called()
        assert service.context_fingerprint()==context
        reopened=ImageWorkflowStateService(knowledge=TagDatabase(tag_path),categories=page.categories)
        assert reopened.context_fingerprint()==context
        session=page.category_workspace.session
        assert session._state.tags[record.id].content_sensitivity.minimum_rating=="sensitive"
        assert session._file_snapshot()==session._initial_files
        page._save_tag_control_change(); app.processEvents()
        save.assert_called_once()
        rebuild.assert_not_called()
        assert events==[] and workspace==[] and len(scopes)==1
    finally:
        page.close(); app.processEvents()


def test_always_ignore_selected_tags_saves_verified_rules_without_changing_knowledge(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication,QMessageBox

    app=QApplication.instance() or QApplication([]); page,tag_path,_=_knowledge_page(monkeypatch,tmp_path,tag_count=3); page.show(); app.processEvents()
    try:
        records=[record for record in page.tags.tags.values() if record.category=="image"]
        ids=tuple(record.id for record in records); before=tag_path.read_bytes()
        monkeypatch.setattr(QMessageBox,"question",lambda *_args:QMessageBox.Yes)
        page._always_ignore_tags(ids); app.processEvents()
        payload=json.loads((tmp_path/"user"/"automation_rules.json").read_text(encoding="utf-8"))
        assert [record["tag"] for record in payload["ignore_rules"]]==[record.display for record in records]
        assert all(record["source"]=="knowledge_workbench" for record in payload["ignore_rules"])
        assert all(record["intent"]=="reject_incoming_evidence" for record in payload["ignore_rules"])
        assert tag_path.read_bytes()==before and not page.category_workspace.has_unsaved_changes()
        page._always_ignore_tags(ids); app.processEvents()
        reloaded=json.loads((tmp_path/"user"/"automation_rules.json").read_text(encoding="utf-8"))
        assert len(reloaded["ignore_rules"])==len(records)
        assert "already have active always-ignore rules" in page.category_workspace.status.text()
    finally:
        page.close(); app.processEvents()


def test_verified_always_ignore_rejects_stale_rules_and_rolls_back_failed_write(monkeypatch,tmp_path):
    import pytest
    from core import AutomationRuleRepository

    defaults=tmp_path/"defaults.json"; user=tmp_path/"user.json"
    defaults.write_text("{}\n",encoding="utf-8"); user.write_text("{}\n",encoding="utf-8")
    stale=AutomationRuleRepository(defaults,user)
    external=AutomationRuleRepository(defaults,user); external.add_ignore_tags_verified(("external tag",))
    external_bytes=user.read_bytes()
    with pytest.raises(RuntimeError,match="changed after this action opened"):
        stale.add_ignore_tags_verified(("stale tag",))
    assert user.read_bytes()==external_bytes

    repository=AutomationRuleRepository(defaults,user); before=user.read_bytes()
    def fail_write():
        user.write_text('{"partial":true}\n',encoding="utf-8")
        raise OSError("synthetic rules failure")
    monkeypatch.setattr(repository.user,"save",fail_write)
    with pytest.raises(OSError,match="synthetic rules failure"):
        repository.add_ignore_tags_verified(("rollback tag",))
    assert user.read_bytes()==before


def test_always_ignore_holds_pending_rule_conversion_without_changing_rules(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication,QMessageBox
    from core.automation_rule_conversion import RulePairAdmission

    app=QApplication.instance() or QApplication([])
    page,tag_path,_=_knowledge_page(monkeypatch,tmp_path,tag_count=3)
    page.show(); app.processEvents()
    try:
        record=next(item for item in page.tags.tags.values() if item.category=="image")
        rules_path=tmp_path/"user"/"automation_rules.json"
        before_rules=rules_path.read_bytes() if rules_path.exists() else None
        before_tags=tag_path.read_bytes()
        admission=RulePairAdmission(tmp_path/"user")
        admission.pending_root.mkdir()
        (admission.pending_root/"synthetic-pending.json").write_text("{}",encoding="utf-8")
        monkeypatch.setattr(QMessageBox,"question",lambda *_args:QMessageBox.Yes)
        page._always_ignore_tags((record.id,)); app.processEvents()
        assert "not saved" in page.category_workspace.status.text()
        assert "recovery is pending" in page.category_workspace.status.text()
        assert (rules_path.read_bytes() if rules_path.exists() else None)==before_rules
        assert tag_path.read_bytes()==before_tags
    finally:
        page.close(); app.processEvents()


def test_category_tree_accepts_multi_tag_chip_drop_and_saves_it(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtCore import QMimeData,QPoint,QPointF,Qt
    from PySide6.QtGui import QDragEnterEvent,QDragLeaveEvent,QDragMoveEvent,QDropEvent
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    from core import TagDatabase
    from qt_app import category_workspace as category_module
    from qt_app.tag_editor import TAG_IDS_MIME,decode_tag_drag_ids

    app=QApplication.instance() or QApplication([]); page,tag_path,_=_knowledge_page(monkeypatch,tmp_path,tag_count=3); page.show(); app.processEvents()
    try:
        workspace=page.category_workspace; tree=workspace.structure_tree; workspace.selected_key=("category","image"); workspace._show_details(workspace.selected_key,refresh_examples=False); app.processEvents()
        chips=workspace.membership_chips._chips; assert len(chips)==2
        chips[0].selection_requested.emit(chips[0].value,Qt.NoModifier); chips[1].selection_requested.emit(chips[1].value,Qt.ControlModifier); app.processEvents()
        source_ids=tuple(workspace._staged_tags().find(value).id for value in workspace.membership_chips.selected_values()); mime=chips[0]._drag_mime_data()
        assert len(source_ids)==2 and decode_tag_drag_ids(mime,workspace._staged_tags())==source_ids
        enter=QDragEnterEvent(QPoint(4,4),Qt.MoveAction,mime,Qt.LeftButton,Qt.NoModifier); tree.dragEnterEvent(enter); assert enter.isAccepted()
        pending=[tree.topLevelItem(index) for index in range(tree.topLevelItemCount())]
        expandable=None
        while pending and expandable is None:
            item=pending.pop(0)
            if workspace._key(item) and item.childCount():expandable=item
            pending.extend(item.child(index) for index in range(item.childCount()))
        assert expandable is not None
        expandable.setExpanded(False); tree.scrollToItem(expandable); app.processEvents(); expand_position=tree.visualItemRect(expandable).center()
        hover=QDragMoveEvent(expand_position,Qt.MoveAction,mime,Qt.LeftButton,Qt.NoModifier); tree.dragMoveEvent(hover); assert hover.isAccepted() and tree._hover_expand_timer.isActive()
        QTest.qWait(tree._hover_expand_timer.interval()+80); app.processEvents(); assert expandable.isExpanded()
        expandable.setExpanded(False); hover=QDragMoveEvent(expand_position,Qt.MoveAction,mime,Qt.LeftButton,Qt.NoModifier); tree.dragMoveEvent(hover); assert tree._hover_expand_timer.isActive()
        tree.dragLeaveEvent(QDragLeaveEvent()); QTest.qWait(tree._hover_expand_timer.interval()+80); app.processEvents(); assert not expandable.isExpanded()
        pending=[tree.topLevelItem(index) for index in range(tree.topLevelItemCount())]; target=None
        while pending:
            item=pending.pop()
            if item.data(0,Qt.UserRole)==("category","composition"):target=item; break
            pending.extend(item.child(index) for index in range(item.childCount()))
        assert target is not None; tree.scrollToItem(target); app.processEvents(); position=tree.visualItemRect(target).center()

        outside=QDragMoveEvent(QPoint(-10,-10),Qt.MoveAction,mime,Qt.LeftButton,Qt.NoModifier); tree.dragMoveEvent(outside); assert not outside.isAccepted()
        outside_drop=QDropEvent(QPointF(-10,-10),Qt.MoveAction,mime,Qt.LeftButton,Qt.NoModifier); tree.dropEvent(outside_drop); assert not outside_drop.isAccepted()

        warnings=[]; monkeypatch.setattr(category_module.QMessageBox,"warning",lambda *args:warnings.append(args[2]))
        stale_mime=QMimeData(); stale_mime.setData(TAG_IDS_MIME,json.dumps((*source_ids,"missing_tag_id")).encode("utf-8"))
        stale_drop=QDropEvent(QPointF(position),Qt.MoveAction,stale_mime,Qt.LeftButton,Qt.NoModifier); tree.dropEvent(stale_drop); app.processEvents()
        assert warnings and "no longer available" in warnings[-1]
        assert all(TagDatabase(tag_path).tags[stable_id].category=="image" for stable_id in source_ids)

        drop=QDropEvent(QPointF(position),Qt.MoveAction,mime,Qt.LeftButton,Qt.NoModifier); tree.dropEvent(drop); app.processEvents()
        assert drop.isAccepted() and not workspace.has_unsaved_changes() and workspace.session.can_undo
        assert workspace.selected_key==("category","image") and workspace.detail_title.text()=="Image"
        restored=TagDatabase(tag_path)
        assert all(restored.tags[stable_id].category=="composition" for stable_id in source_ids)
        pending=[tree.topLevelItem(index) for index in range(tree.topLevelItemCount())]; target=None
        while pending:
            item=pending.pop()
            if item.data(0,Qt.UserRole)==("category","composition"):target=item; break
            pending.extend(item.child(index) for index in range(item.childCount()))
        assert target is not None; tree.scrollToItem(target); app.processEvents(); position=tree.visualItemRect(target).center()
        saved_bytes=tag_path.read_bytes(); no_op_drop=QDropEvent(QPointF(position),Qt.MoveAction,mime,Qt.LeftButton,Qt.NoModifier); tree.dropEvent(no_op_drop); app.processEvents()
        assert no_op_drop.isAccepted() and tag_path.read_bytes()==saved_bytes and not workspace.has_unsaved_changes()
    finally:
        page.close(); app.processEvents()


def test_routine_membership_save_is_backgrounded_and_does_not_publish_broad_ui_refresh(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtCore import QThreadPool
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    from unittest.mock import Mock
    from core import TagDatabase

    class DeferredPool:
        def __init__(self):self.tasks=[]
        def start(self,task):self.tasks.append(task)

    app=QApplication.instance() or QApplication([]); page,tag_path,_=_knowledge_page(monkeypatch,tmp_path,tag_count=3); page.show(); app.processEvents()
    try:
        workspace=page.category_workspace; record=next(item for item in workspace.session.all_tags() if item.category=="image")
        pool=DeferredPool(); workspace.pool=pool; broad=[]; scoped=[]; page.data_changed.connect(lambda:broad.append(True)); page.state.events.subscribe("knowledge_changed",lambda **payload:broad.append(payload)); page.state.events.subscribe("tag_membership_changed",lambda **payload:scoped.append(payload))
        page.refresh_tags=Mock(side_effect=AssertionError("routine membership save rebuilt the hidden tag result model"))
        visible_top_levels=lambda:{id(widget) for widget in app.topLevelWidgets() if widget.isVisible()}
        before=tag_path.read_bytes(); top_levels=visible_top_levels()
        started=time.perf_counter(); assert workspace.apply_tag_category_change((record.id,),"composition"); elapsed=time.perf_counter()-started
        assert elapsed<0.2 and len(pool.tasks)==1 and tag_path.read_bytes()==before
        assert workspace.status.text()=="Saving changes…" and not page.isEnabled()
        assert visible_top_levels()==top_levels

        task=pool.tasks.pop(); save_session=workspace.session; result=task.callable()
        assert not workspace.session.has_changes and workspace.save_in_progress and workspace.has_unsaved_changes()
        assert not workspace.reload_from_live() and workspace.session is save_session
        assert not workspace.discard_staged_changes() and workspace.session is save_session
        blocked=[]; monkeypatch.setattr("qt_app.knowledge_page.QMessageBox.information",lambda *_args:blocked.append(True))
        assert not page.confirm_discard_order_changes() and blocked==[True]
        task.signals.complete.emit(result); app.processEvents()
        assert page.isEnabled() and not workspace.has_unsaved_changes()
        assert TagDatabase(tag_path).tags[record.id].category=="composition"
        assert not broad and scoped==[{
            "tag_ids":(record.id,),"complete":True,
        }]
        assert page.refresh_tags.call_count==0 and visible_top_levels()==top_levels
        assert "Saved category move" in workspace.status.text()

        workspace._undo(); assert len(pool.tasks)==1 and not page.isEnabled(); pool.tasks.pop().run(); app.processEvents()
        assert page.isEnabled() and TagDatabase(tag_path).tags[record.id].category=="image"
        workspace._redo(); assert len(pool.tasks)==1 and not page.isEnabled(); pool.tasks.pop().run(); app.processEvents()
        assert page.isEnabled() and TagDatabase(tag_path).tags[record.id].category=="composition"
        assert not broad and [payload["tag_ids"] for payload in scoped]==[(record.id,),(record.id,),(record.id,)]
        assert page.refresh_tags.call_count==0 and visible_top_levels()==top_levels

        production_pool=QThreadPool(page); workspace.pool=production_pool
        started=time.perf_counter(); assert workspace.apply_tag_category_change((record.id,),"image"); assert time.perf_counter()-started<0.2
        deadline=time.perf_counter()+5
        while workspace._automatic_save_task is not None and time.perf_counter()<deadline:QTest.qWait(20); app.processEvents()
        production_pool.waitForDone(5000); app.processEvents()
        assert workspace._automatic_save_task is None and page.isEnabled()
        assert TagDatabase(tag_path).tags[record.id].category=="image"
        assert not broad and scoped[-1]=={
            "tag_ids":(record.id,),"complete":True,
        }
        assert page.refresh_tags.call_count==0 and visible_top_levels()==top_levels
    finally:
        page.close(); app.processEvents()


def test_category_picker_move_preserves_source_context_and_search(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication,QDialog
    from core import TagDatabase

    app=QApplication.instance() or QApplication([]); page,tag_path,module=_knowledge_page(monkeypatch,tmp_path,tag_count=3); page.show(); app.processEvents()
    try:
        workspace=page.category_workspace; record=next(item for item in workspace.session.all_tags() if item.category=="image")
        workspace.selected_key=("category","image"); workspace._show_details(workspace.selected_key,refresh_examples=False)
        page.knowledge_search.setText("workbench"); app.processEvents()
        class Picker:
            def __init__(self,*_args,**_kwargs):pass
            @staticmethod
            def exec():return QDialog.Accepted
            @staticmethod
            def target_category_id():return "composition"
        monkeypatch.setattr(module,"TagCategoryChangeDialog",Picker)

        page._change_chip_tag_categories((record.id,)); app.processEvents()

        assert TagDatabase(tag_path).tags[record.id].category=="composition"
        assert page.knowledge_search.text()=="workbench" and workspace.search.text()=="workbench"
        assert workspace.selected_key==("category","image")
        assert workspace.structure_tree.currentItem().data(0,module.Qt.UserRole)==("category","image")
        assert workspace.detail_title.text()=="Image"
    finally:
        page.close(); app.processEvents()


def test_category_details_and_confirmed_reparent_autosave_with_persisted_undo_redo(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication,QMessageBox
    from core import CategoryRegistry
    from unittest.mock import Mock

    class DeferredPool:
        def __init__(self):self.tasks=[]
        def start(self,task):self.tasks.append(task)

    app=QApplication.instance() or QApplication([]); page,_,_=_knowledge_page(monkeypatch,tmp_path,tag_count=3); page.show(); app.processEvents()
    try:
        workspace=page.category_workspace; pool=DeferredPool(); workspace.pool=pool
        scoped=[]; broad=[]; rating_scopes=[]; page.state.events.subscribe("category_details_changed",lambda **payload:scoped.append(payload)); page.data_changed.connect(lambda:broad.append(True)); page.content_sensitivity_changed.connect(rating_scopes.append)
        page.refresh_tags=Mock(side_effect=AssertionError("routine category details rebuilt the hidden tag result model"))
        workspace.selected_key=("category","image"); workspace._show_details(workspace.selected_key,refresh_examples=False); app.processEvents()
        original=workspace.session.get("image").description

        workspace.category_description.setPlainText("Reviewed image category"); workspace._stage_details()
        assert len(pool.tasks)==1 and workspace.status.text()=="Saving changes…" and not page.isEnabled()
        pool.tasks.pop().run(); app.processEvents()
        restored=CategoryRegistry(workspace.categories.default_path,workspace.categories.user_path)
        assert restored.get("image").description=="Reviewed image category"
        assert scoped==[{"category_ids":("image",)}] and not broad and not rating_scopes and page.refresh_tags.call_count==0
        assert not workspace.has_unsaved_changes() and workspace.session.can_undo

        workspace._undo(); assert len(pool.tasks)==1; pool.tasks.pop().run(); app.processEvents()
        assert CategoryRegistry(workspace.categories.default_path,workspace.categories.user_path).get("image").description==original
        workspace._redo(); assert len(pool.tasks)==1; pool.tasks.pop().run(); app.processEvents()
        assert CategoryRegistry(workspace.categories.default_path,workspace.categories.user_path).get("image").description=="Reviewed image category"
        assert [payload["category_ids"] for payload in scoped]==[("image",),("image",),("image",)]

        expected_rating_ids=tuple(record.id for record in workspace.session.all_tags() if record.category=="image")
        broad.clear(); workspace.sensitivity_policy.setCurrentIndex(workspace.sensitivity_policy.findData("own")); workspace.category_sensitivity.setCurrentIndex(workspace.category_sensitivity.findData("explicit")); workspace._stage_details()
        assert len(pool.tasks)==1; pool.tasks.pop().run(); app.processEvents()
        assert CategoryRegistry(workspace.categories.default_path,workspace.categories.user_path).get("image").sensitivity_rating=="explicit"
        assert broad==[] and [payload["category_ids"] for payload in scoped]==[("image",),("image",),("image",)]
        assert rating_scopes==[{"tag_ids":expected_rating_ids,"category_ids":("image",),"identity_groups":()}]

        page.refresh_tags.side_effect=None
        monkeypatch.setattr(QMessageBox,"question",lambda *_args:QMessageBox.Yes)
        workspace.category_parent.setCurrentIndex(workspace.category_parent.findData("appearance")); workspace._stage_details(); app.processEvents()
        assert len(pool.tasks)==1 and workspace.has_unsaved_changes()
        pool.tasks.pop().run(); app.processEvents()
        assert not workspace.has_unsaved_changes()
        assert CategoryRegistry(workspace.categories.default_path,workspace.categories.user_path).get("image").parent_id=="appearance"
        assert "Saved Parent category and category details" in workspace.status.text()
        assert broad
        assert rating_scopes[-1]=={"tag_ids":()}
    finally:
        page.close(); app.processEvents()


def test_knowledge_gallery_requests_content_ratings_and_refresh_reuses_existing_cards(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from unittest.mock import Mock
    from qt_app.main_window import TagManagerWindow

    app=QApplication.instance() or QApplication([]); page,_,_=_knowledge_page(monkeypatch,tmp_path,tag_count=2); page.show(); app.processEvents()
    try:
        image=tmp_path/"example.png"; image.write_bytes(b"synthetic")
        requested=[]; page.content_ratings_requested.connect(requested.append)
        page.category_workspace.gallery.set_paths((image,),context="Examples"); app.processEvents()
        assert any(str(image) in {str(value) for value in paths} for paths in requested)

        existing=page.category_workspace.gallery.cards[str(image)]; page.refresh_tags=Mock(side_effect=AssertionError("content safety rebuilt Knowledge"))
        policy=Mock(); shell=SimpleNamespace(knowledge_page=page,content_safety=policy)
        TagManagerWindow._refresh_content_safety_views(shell)
        assert any(call.args==(existing.path,existing) for call in policy.call_args_list)
        assert page.category_workspace.gallery.cards[str(image)] is existing and page.refresh_tags.call_count==0
    finally:
        page.close(); app.processEvents()


def test_automatic_category_move_failure_reloads_clean_live_workspace(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from core import TagDatabase

    app=QApplication.instance() or QApplication([]); page,tag_path,_=_knowledge_page(monkeypatch,tmp_path,tag_count=3); page.show(); app.processEvents()
    try:
        workspace=page.category_workspace; record=next(item for item in workspace.session.all_tags() if item.category=="image"); before=TagDatabase(tag_path).tags[record.id].category
        def fail_save(*_args,**_kwargs):raise OSError("synthetic storage failure")
        monkeypatch.setattr(workspace.session,"save",fail_save)

        assert not workspace.apply_tag_category_change((record.id,),"composition")
        assert TagDatabase(tag_path).tags[record.id].category==before
        assert not workspace.has_unsaved_changes() and workspace.session._state.tags[record.id].category==before
        assert workspace.status.text().startswith("Change was not saved") and "no stale change left to retry" in workspace.status.text()
    finally:
        page.close(); app.processEvents()


def test_stale_category_autosave_reloads_newer_live_knowledge_without_retry_loop(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from core import TagDatabase

    class ImmediatePool:
        @staticmethod
        def start(task):task.run()

    app=QApplication.instance() or QApplication([]); page,tag_path,_=_knowledge_page(monkeypatch,tmp_path,tag_count=3); page.show(); app.processEvents()
    try:
        workspace=page.category_workspace; workspace.pool=ImmediatePool()
        record=next(item for item in workspace.session.all_tags() if item.category=="image"); original_category=record.category
        external=TagDatabase(tag_path); external.add_known_tag("newer external knowledge",category="scene"); external.save()

        assert not workspace.apply_tag_category_change((record.id,),"composition")

        reloaded=TagDatabase(tag_path)
        assert reloaded.tags[record.id].category==original_category
        assert reloaded.find("newer external knowledge") is not None
        assert workspace.session._state.tags[record.id].category==original_category
        assert workspace.session._state.tags.get(reloaded.find("newer external knowledge").id) is not None
        assert not workspace.has_unsaved_changes()
        assert "no stale change left to retry" in workspace.status.text()
        assert not hasattr(workspace,"save_button")
    finally:
        page.close(); app.processEvents()


def test_tag_relationship_controls_save_stable_ids_and_preserve_unset_internal_concept(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtCore import QMimeData,QPoint,QPointF,Qt
    from PySide6.QtGui import QDragEnterEvent,QDropEvent
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    from core import TagDatabase
    from core.knowledge_relationships import ENTAILMENT,SPECIFICITY
    from core.relationship_store import RelationshipStore
    from qt_app.tag_editor import TAG_IDS_MIME,TagChip

    app=QApplication.instance() or QApplication([]); page,tag_path,_=_knowledge_page(monkeypatch,tmp_path,tag_count=3)
    page._confirm_alias_additions=lambda *_args,**_kwargs:True
    page.show(); app.processEvents()
    try:
        specific=page.tags.find("workbench tag 0000"); base=page.tags.find("workbench tag 0001"); implied=page.tags.find("workbench tag 0002")
        keyboard_chip=TagChip(base.display,category_label="Appearance",stable_id=base.id,relationship_label="Base Tag"); opened=[]; keyboard_chip.edit_requested.connect(opened.append); QTest.keyClick(keyboard_chip,Qt.Key_Return); assert opened==[base.id]
        index=page.tag_model.index_for_id(specific.id); page.tag_list.setCurrentIndex(index); page.show_tag(index); app.processEvents()
        assert specific.concept_id is None and not hasattr(page,"tag_concept")
        assert page.tag_parent._apply((base.id,)); app.processEvents()
        implied_mime=QMimeData(); implied_mime.setData(TAG_IDS_MIME,json.dumps((implied.id,)).encode("utf-8")); implied_enter=QDragEnterEvent(QPoint(4,4),Qt.LinkAction,implied_mime,Qt.LeftButton,Qt.NoModifier); page.tag_implies.dragEnterEvent(implied_enter); assert implied_enter.isAccepted()
        implied_drop=QDropEvent(QPointF(4,4),Qt.LinkAction,implied_mime,Qt.LeftButton,Qt.NoModifier); page.tag_implies.dropEvent(implied_drop); app.processEvents(); assert implied_drop.isAccepted()
        page.tag_aliases.input.setText("screen capture"); page.tag_aliases._add(); app.processEvents()
        page.tag_notes.setPlainText("Unrelated autosave"); page._flush_tag_save(); app.processEvents()

        restored=TagDatabase(tag_path).tags[specific.id]
        assert restored.parent_id is None and restored.implies==[]
        assert restored.aliases==[] and restored.concept_id is None
        assert page._tag_alias_service.effective_for_tag(specific.id).aliases==(
            "screen capture",
        )
        relationships=RelationshipStore(tmp_path/"user"/"relationships.json")
        specificity=[
            item for item in relationships.relationships.values()
            if item.kind==SPECIFICITY
            and item.source_endpoint is not None
            and item.source_endpoint.id==specific.id
        ]
        entailment=[
            item for item in relationships.relationships.values()
            if item.kind==ENTAILMENT
            and item.source_endpoint is not None
            and item.source_endpoint.id==specific.id
        ]
        assert len(specificity)==1 and not specificity[0].disabled
        assert tuple(item.id for item in specificity[0].target_endpoints)==(base.id,)
        assert len(entailment)==1 and not entailment[0].disabled
        assert tuple(item.id for item in entailment[0].target_endpoints)==(implied.id,)
        assert not page.tag_parent._apply((base.id,implied.id))
        assert page.tag_parent.values()==(base.id,) and "2-tag selection was not linked" in page.tag_parent.status.text()
        assert not page.tag_implies._apply((implied.id,"missing_tag_id"))
        assert page.tag_implies.values()==(implied.id,) and "complete selection was not linked" in page.tag_implies.status.text()
        assert not page.tag_conflicts._apply((base.id,))
        assert "Rules & Automation" in page.tag_conflicts.status.text()
        assert TagDatabase(tag_path).tags[specific.id].conflicts==[]
        page.tag_parent._remove(base.id); app.processEvents()
        assert TagDatabase(tag_path).tags[specific.id].parent_id is None
        relationships=RelationshipStore(tmp_path/"user"/"relationships.json")
        assert relationships.relationships[specificity[0].id].disabled
    finally:
        page.close(); app.processEvents()


def test_tag_relationship_controls_fail_closed_when_canonical_authority_is_damaged(
    monkeypatch,tmp_path,
):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication,QLabel

    app=QApplication.instance() or QApplication([])
    page,_,_=_knowledge_page(monkeypatch,tmp_path,tag_count=2)
    page.show(); app.processEvents()
    try:
        relationship_path=tmp_path/"user"/"relationships.json"
        relationship_path.parent.mkdir(parents=True,exist_ok=True)
        relationship_path.write_text("{damaged",encoding="utf-8")
        page._reload_tag_semantic_relationships()
        page._reload_tag_aliases()
        record=page.tags.find("workbench tag 0000")
        page._load_tag_record_into_editor(record)
        app.processEvents()

        assert page._tag_alias_service is None
        assert page.tag_aliases.add_button.isHidden()
        assert any(
            "Canonical Other Name authority is unavailable" in label.text()
            for label in page.tag_aliases.findChildren(QLabel)
        )
        assert page._tag_semantic_service is None
        assert page.tag_parent.add_button.isHidden()
        assert page.tag_implies.add_button.isHidden()
        assert "Canonical Broader Tag and Also Means authority is unavailable" in page.tag_parent.status.text()
        assert not page.tag_parent._apply((page.tags.find("workbench tag 0001").id,))
    finally:
        page.close(); app.processEvents()


def test_tag_details_blocks_reassigning_owned_other_name_and_requires_merge(
    monkeypatch,tmp_path,
):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication,QDialog,QPushButton
    from core import TagDatabase
    from core.knowledge_relationships import IDENTITY_ALIAS
    from core.relationship_store import RelationshipStore

    app=QApplication.instance() or QApplication([])
    page,tag_path,module=_knowledge_page(monkeypatch,tmp_path,tag_count=2)
    page.show(); app.processEvents()
    first=page.tags.find("workbench tag 0000")
    second=page.tags.find("workbench tag 0001")
    page._confirm_alias_additions=lambda *_args,**_kwargs:True
    try:
        page._load_tag_record_into_editor(first)
        page.tag_aliases.set_values(("shared spelling",))
        page._tag_relationship_dirty_fields.add("aliases")
        assert page._save_tag(auto=True)

        relationships=RelationshipStore(module.RELATIONSHIPS_PATH)
        aliases=[
            item for item in relationships.relationships.values()
            if item.kind==IDENTITY_ALIAS and not item.disabled
        ]
        assert len(aliases)==1
        assert aliases[0].target_endpoints[0].id==first.id
        assert TagDatabase(tag_path).find("shared spelling") is None
        assert page._tag_alias_service.resolve("shared spelling").tag_id==first.id
        notice=page.downstream_updates.load()
        assert notice.active and notice.stable_ids==(first.id,)
        assert notice.source_names==("shared spelling",)
        assert "Update Matching Images" in page.tag_save_status.text()

        page._load_tag_record_into_editor(second)
        page.tag_aliases.set_values(("shared spelling",))
        page._tag_relationship_dirty_fields.add("aliases")
        del page._confirm_alias_additions
        merged=[]
        page.category_workspace.merge_tag_ids=lambda values:merged.append(tuple(values))

        def choose_merge(dialog):
            next(
                button for button in dialog.findChildren(QPushButton)
                if button.text()=="Merge Duplicate Tags…"
            ).click()
            return QDialog.Rejected

        monkeypatch.setattr(module.TagAliasPreflightDialog,"exec",choose_merge)
        assert not page._save_tag(auto=True)
        app.processEvents()

        saved=TagDatabase(tag_path)
        assert saved.tags[first.id].aliases==[]
        assert saved.tags[second.id].aliases==[]
        assert saved.find("shared spelling") is None
        assert page._tag_alias_service.resolve("shared spelling").tag_id==first.id
        assert merged==[(second.id,first.id)]
        assert "duplicate-Tag review" in page.tag_save_status.text()
    finally:
        page.close(); app.processEvents()


def test_tag_details_blocks_other_name_removal_until_matching_images_are_reviewed(
    monkeypatch,tmp_path,
):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from types import SimpleNamespace
    from PySide6.QtWidgets import QApplication,QDialog,QPushButton
    from core import TagAliasChange,TagDatabase

    app=QApplication.instance() or QApplication([])
    page,tag_path,module=_knowledge_page(monkeypatch,tmp_path,tag_count=1)
    record=page.tags.find("workbench tag 0000")
    page._tag_alias_service.apply((TagAliasChange(
        record.id,("old spelling",),source="test",reason="removal preflight fixture",
    ),))
    page._reload_tag_aliases()
    page.state.dataset.index=SimpleNamespace(evidence_snapshot_token=lambda:("synthetic",1,0),all_records=lambda:[SimpleNamespace(
        tags=["old spelling"],
        tag_sources={"old spelling":["Confirmed Image Knowledge","Adjacent TXT"]},
    )])
    opened=[]
    page.open_dataset.connect(
        lambda function_id,scope:opened.append((function_id,scope))
    )

    def choose_matching(dialog):
        next(
            button for button in dialog.findChildren(QPushButton)
            if button.text()=="Review Matching Images…"
        ).click()
        return QDialog.Rejected

    monkeypatch.setattr(module.TagAliasPreflightDialog,"exec",choose_matching)
    page.show(); app.processEvents()
    try:
        page._load_tag_record_into_editor(record)
        page.tag_aliases.set_values(())
        page._tag_relationship_dirty_fields.add("aliases")

        assert not page._save_tag(auto=True)

        saved=TagDatabase(tag_path)
        assert saved.tags[record.id].aliases==[]
        assert page._tag_alias_service.effective_for_tag(record.id).aliases==(
            "old spelling",
        )
        assert opened and opened[0][0]=="dataset.image_facts.update_matching"
        assert opened[0][1]["stable_ids"]==(record.id,)
        assert opened[0][1]["source_names"]==("old spelling",)
        notice=page.downstream_updates.load()
        assert notice.active and notice.cached_possible_count==1
        assert "paused until matching image Tags are reviewed" in page.tag_save_status.text()
    finally:
        page.close(); app.processEvents()


def test_tag_details_removal_materializes_disabled_authority_for_legacy_alias(
    monkeypatch,tmp_path,
):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from core.knowledge_relationships import IDENTITY_ALIAS
    from core.relationship_store import RelationshipStore

    app=QApplication.instance() or QApplication([])
    page,_tag_path,module=_knowledge_page(monkeypatch,tmp_path,tag_count=1)
    record=page.tags.find("workbench tag 0000")
    record.aliases=["legacy spelling"]; page.tags._rebuild_lookup(); page.tags.save()
    page._reload_tag_aliases(); page._confirm_alias_additions=lambda *_args,**_kwargs:True
    page.show(); app.processEvents()
    try:
        page._load_tag_record_into_editor(record)
        page.tag_aliases.set_values(())
        page._tag_relationship_dirty_fields.add("aliases")

        assert page._save_tag(auto=True)

        relationships=RelationshipStore(module.RELATIONSHIPS_PATH)
        alias=next(
            item for item in relationships.relationships.values()
            if item.kind==IDENTITY_ALIAS
        )
        assert alias.disabled
        assert alias.source_endpoint.label=="legacy spelling"
        assert page.tags.tags[record.id].aliases==[]
        assert page.tags.find("legacy spelling") is None
    finally:
        page.close(); app.processEvents()


def test_tag_details_shows_reciprocal_contrary_value_as_read_only(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from core import TagDatabase

    app=QApplication.instance() or QApplication([]); page,tag_path,_=_knowledge_page(monkeypatch,tmp_path,tag_count=2)
    page.show(); app.processEvents()
    try:
        first=page.tags.find("workbench tag 0000"); second=page.tags.find("workbench tag 0001")
        second.conflicts=[first.id]
        page.tags._rebuild_lookup(); page.tags.save()
        index=page.tag_model.index_for_id(first.id); page.tag_list.setCurrentIndex(index); page.show_tag(index); app.processEvents()

        assert page.tag_conflicts.values()==(second.id,)
        assert "Rules & Automation" in page.tag_conflicts.status.text()
        assert not page.tag_conflicts._apply(())
        assert not page.tag_parent._apply((second.id,))
        assert "both" in page.tag_parent.status.text()
        assert TagDatabase(tag_path).tags[first.id].conflicts==[]
        assert TagDatabase(tag_path).tags[second.id].conflicts==[first.id]
    finally:
        page.close(); app.processEvents()


def test_tag_details_resolves_category_inheritance_and_can_make_member_the_anchor(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from core import CategoryRegistry,TagDatabase
    from core.relationship_store import RelationshipStore

    app=QApplication.instance() or QApplication([]); page,tag_path,_=_knowledge_page(monkeypatch,tmp_path,tag_count=3); page.show(); app.processEvents()
    try:
        page.category_workspace.pool=ImmediatePool()
        anchor=page.tags.find("workbench tag 0000"); member=page.tags.find("workbench tag 0002"); category=page.categories.get("image")
        page.categories.update(
            category.id,name=category.name,parent_id=category.parent_id,description=category.description,
            color=category.color,color_policy=category.color_policy,base_tag_id=anchor.id,base_tag_policy="own",
            sensitivity_rating="questionable",sensitivity_policy="own",
        )
        page.categories.save_user(); page.category_workspace.reload_from_live()
        member_index=page.tag_model.index_for_id(member.id); page.tag_list.setCurrentIndex(member_index); page.show_tag(member_index); app.processEvents()

        assert page.tag_parent.values()==()
        assert page.tag_sensitivity.currentData()==""
        assert page.tag_base_effective.text()=="Inherited from Image"
        assert page.tag_effective_base.values()==(anchor.id,)
        assert "Questionable • Inherited from" in page.tag_sensitivity_effective.text()
        page.tag_notes.setPlainText("inheritance remains effective"); page._flush_tag_save(); app.processEvents()
        restored=TagDatabase(tag_path).tags[member.id]
        assert restored.parent_id is None and restored.content_sensitivity.minimum_rating==""

        derived_events=[]
        page.state.events.subscribe(
            "knowledge_changed",lambda **payload:derived_events.append(payload),
        )
        page.tag_make_category_base.click(); app.processEvents()
        restored_categories=CategoryRegistry(page.categories.default_path,page.categories.user_path)
        assert restored_categories.get("image").base_tag_id==""
        restored_categories.configure_category_base_authority(
            RelationshipStore(tmp_path/"user"/"relationships.json").relationships.values(),
        )
        direct_base=restored_categories.direct_category_base("image")
        assert direct_base.policy=="own" and direct_base.base_tag_id==member.id
        assert page.categories.direct_category_base("image").base_tag_id==member.id
        assert page.category_workspace.session.direct_category_base("image").base_tag_id==member.id
        assert page.tag_make_category_base.text()=="Category Base Tag"
        assert page.tag_base_effective.text()=="This is the Base Tag for its category"
        assert page.tag_effective_base.values()==(member.id,)
        assert len(derived_events)==1
        assert derived_events[0]["dependency_kind"]=="relationship"
        assert derived_events[0]["complete"] is True
        assert set(derived_events[0]["tag_ids"])=={anchor.id,member.id}
        assert len(derived_events[0]["relationship_ids"])==1
        assert derived_events[0]["relationship_ids"][0].startswith("category_base.")
    finally:
        page.close(); app.processEvents()


@pytest.mark.parametrize("category,kind",[("character_identity","character"),("copyright_series","series")])
def test_unlinked_character_tag_sets_up_editable_record_on_open(monkeypatch,tmp_path,category,kind):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication,QDialog
    from qt_app.character_record_editor import CharacterRecordEditorDialog

    app=QApplication.instance() or QApplication([]); page,_,_=_knowledge_page(monkeypatch,tmp_path,tag_count=2); page.show(); app.processEvents()
    try:
        tag=page.tags.add_known_tag("Synthetic New Identity",category=category); page.tags.save()
        page.current_tag_id=tag.id; page._refresh_tag_identity(tag.id); app.processEvents()
        assert page.tag_editor_tabs.isTabVisible(page.tag_identity_tab_index)
        assert not page.tag_identity_notice.isHidden()
        assert not page.tag_identity_link_existing.isHidden()
        events=[]; page.scoped_data_changed.connect(events.append)
        page.tag_identity_repair_button.click()
        assert page.tag_editor_tabs.currentIndex()==page.tag_identity_tab_index
        app.processEvents()
        assert len(events)==1 and events[0]["complete"]
        assert events[0]["tag_ids"]==(tag.id,)

        records=page.characters.characters if kind=="character" else page.characters.series
        linked=[record for record in records.values() if page.characters.entity_tag_id(kind,record.id)==tag.id]
        assert len(linked)==1 and linked[0].name==tag.display
        assert page.workbench.isVisible()
        assert page.tag_identity_inline_editor is not None
        assert page.tag_identity_inline_editor.kind==kind
        assert page.tag_identity_inline_editor.record_id==linked[0].id
        assert page.tag_identity_create_character.isHidden()
        assert page.tag_identity_link_existing.isHidden()
        assert not page.tag_identity_notice.isHidden()
        assert page.tag_identity_repair_button.text().startswith("Edit ")
    finally:
        page.close(); app.processEvents()


def test_existing_tag_repair_links_in_place_and_preserves_pending_tag_edits(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication,QDialog,QMessageBox
    import qt_app.knowledge_page as module

    app=QApplication.instance() or QApplication([])
    page,_,_=_knowledge_page(monkeypatch,tmp_path,tag_count=2)
    try:
        tag=page.tags.add_known_tag("Synthetic Existing Hero",category="character_identity"); page.tags.save()
        character=page.characters.add_character(tag.display)
        page.current_tag_id=tag.id; page._refresh_tag_identity(tag.id)
        visited=[]
        def review(dialog):
            assert dialog.tag_id==tag.id
            assert dialog.parentWidget() is page
            visited.append(dialog)
            dialog.table.setCurrentIndex(dialog.model.index_for_id(f"character:{character.id}"))
            dialog.review_button.click()
            return QDialog.Accepted
        monkeypatch.setattr(module.CharacterTagBridgeDialog,"exec",review)
        monkeypatch.setattr(QMessageBox,"question",lambda *_a,**_k:QMessageBox.Yes)
        monkeypatch.setattr(QMessageBox,"information",lambda *_a,**_k:QMessageBox.Ok)
        events=[]; page.scoped_data_changed.connect(events.append)
        page._tag_dialog_batch_edit=True; page._tag_save_pending=True
        page._link_tag_identity()
        assert not visited and not page.characters.entity_tag_id("character",character.id)
        assert page._tag_save_pending
        page._tag_save_pending=False
        page.tag_identity_link_existing.click(); app.processEvents()
        assert len(visited)==1
        assert page.characters.entity_tag_id("character",character.id)==tag.id
        assert page.tag_identity_inline_editor.record_id==character.id
        assert page.tag_identity_repair_button.text().startswith("Edit ")
        assert len(events)==1 and events[0]["tag_ids"]==(tag.id,)
    finally:
        page.close(); app.processEvents()


@pytest.mark.parametrize("category,kind",[("character_identity","character"),("copyright_series","series")])
@pytest.mark.parametrize("bound",[False,True])
def test_saved_character_designation_sets_up_record_and_focuses_editor(monkeypatch,tmp_path,category,kind,bound):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    app=QApplication.instance() or QApplication([])
    page,_,_=_knowledge_page(monkeypatch,tmp_path,tag_count=2,bound=bound)
    try:
        tag=page.tags.find("workbench tag 0000")
        page._load_tag_record_into_editor(tag,changing_record=True,load_examples=False)
        page._fill_category_combo(page.tag_category,category)
        assert page._save_tag(auto=True)
        app.processEvents()
        assert page.tag_identity_inline_editor is not None
        assert page.tag_identity_inline_editor.kind==kind
        assert page.tag_editor_tabs.currentIndex()==page.tag_identity_tab_index
        assert not page.has_active_background_work()
    finally:
        page.close(); app.processEvents()


def test_automatic_setup_is_background_and_rejects_changed_tag(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    app=QApplication.instance() or QApplication([])
    page,_,_=_knowledge_page(monkeypatch,tmp_path,tag_count=2)
    pending=[]
    page.pool=SimpleNamespace(start=pending.append)
    try:
        tag=page.tags.add_known_tag("Async Hero",category="character_identity");page.tags.save()
        page.current_tag_id=tag.id;page._refresh_tag_identity(tag.id)
        page._setup_tag_identity(tag.id)
        assert page.has_active_background_work() and not page.tag_editor_panel.isEnabled()
        assert len(pending)==1 and not page.characters.characters
        tag.category="image";page.tags.save()
        pending.pop().run();app.processEvents()
        assert not page.has_active_background_work() and page.tag_editor_panel.isEnabled()
        assert not page.characters.characters
        assert "Tag changed" in page.tag_identity_status.text()
    finally:
        page.close(); app.processEvents()


def test_automatic_setup_retains_bound_profile_and_visible_retry_after_recovery_hold(monkeypatch,tmp_path):
    from PySide6.QtWidgets import QApplication
    from core import character_tag_bridge as module
    app=QApplication.instance() or QApplication([])
    page,_,_=_knowledge_page(monkeypatch,tmp_path,tag_count=2,bound=True)
    pending=[]; page.pool=SimpleNamespace(start=pending.append)
    requests=[]; original=module.setup_character_tag_record
    def setup(request):
        assert request.rule_pair_admission==page.tags.rule_pair_admission
        requests.append(request)
        return original(request)
    monkeypatch.setattr(module,"setup_character_tag_record",setup)
    try:
        tag=page.tags.add_known_tag("Bound Async Hero",category="character_identity"); page.tags.save()
        page.current_tag_id=tag.id; page._refresh_tag_identity(tag.id)
        page._setup_tag_identity(tag.id)
        assert len(pending)==1 and not page.tag_editor_panel.isEnabled()
        hold=page.tags.rule_pair_admission.pending_root
        hold.mkdir(); receipt=hold/"opaque"; receipt.write_bytes(b"pending")
        before={path:path.read_bytes() for path in page.characters.data_dir.glob("*.json")}
        pending.pop().run(); app.processEvents()
        assert not page.has_active_background_work() and page.tag_editor_panel.isEnabled()
        assert "recovery is pending" in page.tag_identity_status.text()
        assert "Reopen Character Knowledge to retry" in page.tag_identity_status.text()
        assert not page.characters.characters
        assert {path:path.read_bytes() for path in before}==before
        # Synthetic fixture represents separately completed recovery; no UI or
        # service is granted authority to discard an opaque pending record.
        receipt.unlink()
        page._setup_tag_identity(tag.id)
        assert len(pending)==1
        pending.pop().run(); app.processEvents()
        assert len(requests)==2 and page.tag_identity_inline_editor is not None
        assert page.tag_identity_inline_editor.kind=="character"
        assert not page.has_active_background_work() and page.tag_editor_panel.isEnabled()
    finally:
        page.close(); app.processEvents()


@pytest.mark.parametrize("hold",["ambiguous","role_transfer"])
def test_automatic_setup_keeps_uncertain_association_in_review(monkeypatch,tmp_path,hold):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    app=QApplication.instance() or QApplication([])
    page,_,_=_knowledge_page(monkeypatch,tmp_path,tag_count=2)
    try:
        tag=page.tags.add_known_tag("Shared Identity",category="character_identity");page.tags.save()
        if hold=="ambiguous":
            first=page.characters.add_series("First World");second=page.characters.add_series("Second World")
            page.characters.add_character(tag.display,series_id=first.id)
            page.characters.add_character(tag.display,series_id=second.id)
        else:
            page.characters.add_series(tag.display,knowledge_tag={"tag_id":tag.id,"status":"reviewed"})
        page.current_tag_id=tag.id;page._refresh_tag_identity(tag.id)
        before={path:path.read_bytes() for path in page.characters.data_dir.glob("*.json")}
        page._setup_tag_identity(tag.id);app.processEvents()
        assert page.tag_identity_inline_editor is None
        assert "need review" in page.tag_identity_status.text()
        assert page.tag_identity_link_existing.isEnabled()
        assert {path:path.read_bytes() for path in before}==before
    finally:
        page.close();app.processEvents()


def test_alternate_category_remains_descriptive_in_tag_details(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication

    app=QApplication.instance() or QApplication([]); page,_,_=_knowledge_page(monkeypatch,tmp_path,tag_count=2); page.show(); app.processEvents()
    try:
        tag=page.tags.add_known_tag("Hero unusual presentation",category="alternate")
        page.tags.save()
        page.current_tag_id=tag.id
        page._fill_category_combo(page.tag_category,"alternate")
        page._refresh_tag_semantic_role()
        page._refresh_tag_identity(tag.id)
        app.processEvents()

        assert page.categories.effective_semantic_role("alternate")==""
        assert page.tag_semantic_role.text()=="Ordinary SDXL Tag"
        assert not page.tag_editor_tabs.isTabVisible(page.tag_identity_tab_index)
        assert page.tag_identity_create_source.isHidden()
        assert page.tag_identity_create_character.isHidden()
        assert page.tag_identity_create_outfit.isHidden()
    finally:
        page.close(); app.processEvents()


def test_tag_relationship_autosave_failure_keeps_prior_file_and_retryable_editor(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from core import TagDatabase
    from core.knowledge_relationships import SPECIFICITY
    from core.relationship_store import RelationshipStore

    app=QApplication.instance() or QApplication([]); page,tag_path,_=_knowledge_page(monkeypatch,tmp_path,tag_count=2); page.show(); app.processEvents()
    try:
        specific=page.tags.find("workbench tag 0000"); base=page.tags.find("workbench tag 0001"); index=page.tag_model.index_for_id(specific.id); page.show_tag(index); app.processEvents()
        import core.tag_semantic_relationships as semantic_module
        original_save=semantic_module._atomic_json
        failed=False
        def fail_save(path,payload):
            nonlocal failed
            if path==tag_path and not failed:
                failed=True
                raise OSError("synthetic storage failure")
            return original_save(path,payload)
        monkeypatch.setattr(semantic_module,"_atomic_json",fail_save)

        assert page.tag_parent._apply((base.id,)); app.processEvents()
        assert TagDatabase(tag_path).tags[specific.id].parent_id is None
        relationships=RelationshipStore(tmp_path/"user"/"relationships.json")
        assert not any(
            item.kind==SPECIFICITY
            and item.source_endpoint is not None
            and item.source_endpoint.id==specific.id
            and not item.disabled
            for item in relationships.relationships.values()
        )
        assert page.tag_parent.values()==(base.id,) and page._tag_save_pending and "Not saved" in page.tag_save_status.text()

        monkeypatch.setattr(semantic_module,"_atomic_json",original_save); page._flush_tag_save(); app.processEvents()
        assert TagDatabase(tag_path).tags[specific.id].parent_id is None
        relationships=RelationshipStore(tmp_path/"user"/"relationships.json")
        specificity=[
            item for item in relationships.relationships.values()
            if item.kind==SPECIFICITY
            and item.source_endpoint is not None
            and item.source_endpoint.id==specific.id
            and not item.disabled
        ]
        assert len(specificity)==1
        assert tuple(item.id for item in specificity[0].target_endpoints)==(base.id,)
        assert not page._tag_save_pending
        assert page.tag_save_status.text().startswith("Saved automatically.")
        assert "No optional image or file update is pending" in page.tag_save_status.text()
    finally:
        page.close(); app.processEvents()


def test_tag_editor_category_autosave_refreshes_open_category_membership(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from core import TagDatabase

    app=QApplication.instance() or QApplication([]); page,tag_path,_=_knowledge_page(monkeypatch,tmp_path,tag_count=2); page.show(); app.processEvents()
    try:
        record=page.tags.find("workbench tag 0000"); workspace=page.category_workspace
        image=tmp_path/"category-change.png"
        page.state.dataset.index=SimpleNamespace(evidence_snapshot_token=lambda:("synthetic",1,0),all_records=lambda:(
            SimpleNamespace(
                path=image,tags=(record.display,),
                tag_sources={record.display:("Confirmed Image Knowledge",)},
                sidecar_exists=True,
            ),
        ))
        workspace.selected_key=("category","image"); workspace._show_details(workspace.selected_key,refresh_examples=False)
        assert workspace.membership_chips.index_of(record.display)>=0
        gallery_reloads=[]; monkeypatch.setattr(workspace,"_load_examples",lambda key:gallery_reloads.append(key))

        page.show_tag(page.tag_model.index_for_id(record.id)); page.tag_category.setCurrentIndex(page.tag_category.findData("composition"))
        page._save_tag_control_change(); app.processEvents()

        assert TagDatabase(tag_path).tags[record.id].category=="composition"
        assert workspace.selected_key==("category","image")
        assert workspace.membership_chips.index_of(record.display)==-1
        assert workspace.detail_title.text()=="Image"
        assert gallery_reloads==[]
        notice=page.downstream_updates.load_projection()
        assert notice.affected_tag_ids==(record.id,)
        assert notice.cached_affected_image_count==1
        assert notice.captions_pending and notice.metadata_pending
        assert "Update Captions" in page.tag_save_status.text()
    finally:
        page.close(); app.processEvents()


def test_tag_details_order_save_persists_exact_projection_scope(
    monkeypatch,tmp_path,
):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication

    app=QApplication.instance() or QApplication([])
    page,_tag_path,_module=_knowledge_page(monkeypatch,tmp_path,tag_count=2)
    record=page.tags.find("workbench tag 0000")
    image=tmp_path/"order-change.png"
    page.state.dataset.index=SimpleNamespace(evidence_snapshot_token=lambda:("synthetic",1,0),all_records=lambda:(
        SimpleNamespace(
            path=image,tags=(record.display,),
            tag_sources={record.display:("Confirmed Image Knowledge",)},
            sidecar_exists=True,
        ),
    ))
    page.show(); app.processEvents()
    try:
        page.show_tag(page.tag_model.index_for_id(record.id)); app.processEvents()
        page.tag_priority.setValue(page.tag_priority.value()+1)
        page._mark_tag_ordering_edited()
        page._save_tag_control_change(); app.processEvents()

        notice=page.downstream_updates.load_projection()
        assert notice.affected_tag_ids==(record.id,)
        assert notice.cached_affected_image_count==1
        assert notice.change_labels==(f'Saved Tag Details for "{record.display}"',)
        assert notice.pending_targets==("captions","metadata")
    finally:
        page.close(); app.processEvents()


def test_tag_reference_picker_bounds_twenty_thousand_existing_tags(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from core import CategoryRegistry,TagDatabase
    from core.paths import DEFAULTS_DIR
    from qt_app.tag_relationship_editor import TagReferencePickerDialog

    app=QApplication.instance() or QApplication([])
    categories=CategoryRegistry(DEFAULTS_DIR/"categories.json",tmp_path/"categories.json"); tags=TagDatabase(tmp_path/"tags.json")
    for index in range(20_050):tags.add_known_tag(f"workbench tag {index:05d}",category="image",rebuild_lookup=False)
    tags._rebuild_lookup()
    try:
        dialog=TagReferencePickerDialog(tags,categories)
        assert dialog.model.total_count==20_050 and dialog.model.rowCount()==dialog.PAGE_SIZE and not dialog.load_more.isHidden()
        dialog.search.setText("workbench tag 20049"); app.processEvents()
        assert dialog.model.total_count==1 and dialog.model.rowCount()==1
        assert dialog.selected_tag_id()==tags.find("workbench tag 20049").id
    finally:dialog.close(); app.processEvents()


def test_tag_reference_picker_can_bound_choices_to_character_identity(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from core import CategoryRegistry,TagDatabase
    from core.paths import DEFAULTS_DIR
    from qt_app.tag_relationship_editor import TagReferencePickerDialog

    app=QApplication.instance() or QApplication([])
    categories=CategoryRegistry(DEFAULTS_DIR/"categories.json",tmp_path/"categories.json"); tags=TagDatabase(tmp_path/"tags.json")
    identity=tags.add_known_tag("Example Hero",category="character_identity")
    tags.add_known_tag("Not a character",category="action")
    try:
        dialog=TagReferencePickerDialog(tags,categories,category_ids=("character_identity",))
        assert dialog.model.total_count==1
        assert dialog.selected_tag_id()==identity.id
        assert dialog.model.index(0,1).data()==categories.path_label("character_identity")
    finally:dialog.close(); app.processEvents()


def test_tag_pickers_search_canonical_other_names_and_hide_disabled_projection(
    monkeypatch,tmp_path,
):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from core import CategoryRegistry,TagDatabase
    from core.knowledge_relationships import (
        IDENTITY_ALIAS,KnowledgeRelationship,RelationshipEndpoint,
    )
    from core.paths import DEFAULTS_DIR
    from core.relationship_store import RelationshipStore
    from core.tag_alias_relationships import TagAliasRelationshipService
    from qt_app.knowledge_page import AddTagToCategoryDialog
    from qt_app.tag_relationship_editor import TagReferencePickerDialog

    app=QApplication.instance() or QApplication([])
    categories=CategoryRegistry(
        DEFAULTS_DIR/"categories.json",tmp_path/"user"/"categories.json",
    )
    tags=TagDatabase(tmp_path/"user"/"tags.json")
    record=tags.add_known_tag("Preferred Hero",category="character_identity")
    record.aliases=["Retired Hero"]; tags.save()
    default=tmp_path/"defaults"/"relationships.json"
    user=tmp_path/"user"/"relationships.json"
    default.parent.mkdir(parents=True)
    RelationshipStore(default).save_verified()
    store=RelationshipStore(user)
    store.replace((
        KnowledgeRelationship(
            id="alias.retired_hero",kind=IDENTITY_ALIAS,disabled=True,
            endpoints=(
                RelationshipEndpoint("alias_text","retired hero","Retired Hero"),
                RelationshipEndpoint("tag",record.id,record.display),
            ),
        ),
        KnowledgeRelationship(
            id="alias.current_hero",kind=IDENTITY_ALIAS,
            endpoints=(
                RelationshipEndpoint("alias_text","current hero","Current Hero"),
                RelationshipEndpoint("tag",record.id,record.display),
            ),
        ),
    )); store.save_verified()
    TagAliasRelationshipService(tags,default_path=default,user_path=user)
    add_dialog=AddTagToCategoryDialog(
        tags.tags.values(),categories,"character_identity",knowledge=tags,
    )
    picker=TagReferencePickerDialog(tags,categories)
    try:
        add_dialog.search.setText("current hero"); app.processEvents()
        assert add_dialog.results.topLevelItemCount()==1
        assert add_dialog.results.topLevelItem(0).text(1)=="Current Hero"
        add_dialog.search.setText("retired hero"); app.processEvents()
        assert add_dialog.results.topLevelItemCount()==0

        picker.search.setText("current hero"); app.processEvents()
        assert picker.model.total_count==1
        assert picker.selected_tag_id()==record.id
        picker.search.setText("retired hero"); app.processEvents()
        assert picker.model.total_count==0
    finally:
        add_dialog.close(); picker.close(); app.processEvents()


def test_tag_alias_focus_completion_adds_visible_chip_with_clear_remove_action(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication,QPushButton

    app=QApplication.instance() or QApplication([]); page,_,_=_knowledge_page(monkeypatch,tmp_path,tag_count=2)
    removal_reviews=[]
    def confirm_aliases(_record,aliases,*,action="attach"):
        if action=="remove":
            removal_reviews.append(tuple(aliases))
            assert "enter alias" in page.tag_aliases.values()
        return True
    page._confirm_alias_additions=confirm_aliases
    page.show(); app.processEvents()
    try:
        index=page.tag_model.index(0,0); tag=page.tags.tags[page.tag_model.stable_id(index)]; page.tag_list.setCurrentIndex(index); page.show_tag(index); app.processEvents()
        page.tag_aliases.input.setFocus(); QTest.keyClicks(page.tag_aliases.input,"focus alias")
        QTest.keyClick(page.tag_aliases.input,Qt.Key_Tab); app.processEvents()
        page.tag_aliases.input.setFocus(); QTest.keyClicks(page.tag_aliases.input,"enter alias"); QTest.keyClick(page.tag_aliases.input,Qt.Key_Return); app.processEvents()
        page.tag_aliases.input.setText("button alias"); page.tag_aliases.add_button.click(); app.processEvents()
        page.tag_aliases.input.setText("  BUTTON   ALIAS  "); page.tag_aliases.add_button.click(); app.processEvents()
        assert page.tag_aliases.values()==("focus alias","enter alias","button alias"), page.tag_save_status.text()
        assert page.tags.tags[tag.id].aliases==[]
        assert page._tag_alias_service.effective_for_tag(tag.id).aliases==(
            "focus alias","enter alias","button alias",
        )
        tag.provenance.append({
            "source":"test","action":"canonical_rename",
            "previous_display":"enter alias",
        })
        remove_buttons=[button for button in page.tag_aliases.findChildren(QPushButton) if button.text()=="Remove"]
        remove=next(button for button in remove_buttons if "enter alias" in button.toolTip())
        assert "Remove alias" in remove.accessibleName() and remove.focusPolicy()!=Qt.NoFocus
        remove.click(); app.processEvents()
        assert removal_reviews==[("enter alias",)]
        assert page.tag_aliases.values()==("focus alias","button alias")
        assert page.tags.tags[tag.id].aliases==[]
        assert page._tag_alias_service.effective_for_tag(tag.id).aliases==(
            "focus alias","button alias",
        )
    finally:
        page.close(); app.processEvents()


def test_blocked_alias_removal_leaves_modal_before_matching_image_handoff(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication,QDialog,QPushButton
    from core import TagAliasChange

    app=QApplication.instance() or QApplication([])
    page,_,knowledge_module=_knowledge_page(monkeypatch,tmp_path,tag_count=2)
    page.show(); app.processEvents()
    editor=QDialog(page); editor.show(); app.processEvents()
    opened=[]; parents=[]

    class MatchingReviewDialog:
        def __init__(self,plan,_tags,*,parent=None):
            assert plan.blockers[0].status=="impact_unavailable"
            parents.append(parent); self.choice="matching"

        def exec(self):return QDialog.Rejected

        @staticmethod
        def matching_scope():
            return {
                "kind":"alias_lifecycle",
                "origin":"other_name_preflight",
                "stable_ids":("workbench_tag_0000",),
                "source_names":("old spelling",),
                "label":"Correct matching image Tags before removing Other Names",
            }

    monkeypatch.setattr(
        knowledge_module,"TagAliasPreflightDialog",MatchingReviewDialog,
    )
    page.open_dataset.connect(
        lambda action,scope:opened.append((action,dict(scope)))
    )
    try:
        index=page.tag_model.index(0,0)
        tag=page.tags.tags[page.tag_model.stable_id(index)]
        page._tag_alias_service.apply((TagAliasChange(
            tag.id,("old spelling",),source="test",reason="modal regression",
        ),))
        page.tags.load(); page._reload_tag_aliases()
        page.tag_list.setCurrentIndex(index); page.show_tag(index)
        page._active_tag_editor_dialog=editor
        app.processEvents()

        remove=next(
            button for button in page.tag_aliases.findChildren(QPushButton)
            if button.text()=="Remove" and "old spelling" in button.toolTip()
        )
        remove.click(); QTest.qWait(20); app.processEvents()

        assert parents==[editor]
        assert not editor.isVisible()
        assert page.tag_aliases.values()==("old spelling",)
        assert page.tags.tags[tag.id].aliases==[]
        assert page.tags.effective_aliases(tag)==("old spelling",)
        assert "aliases" not in page._tag_relationship_dirty_fields
        assert not page._tag_save_pending
        assert opened==[(
            "dataset.image_facts.update_matching",
            {
                "kind":"alias_lifecycle",
                "origin":"other_name_preflight",
                "stable_ids":("workbench_tag_0000",),
                "source_names":("old spelling",),
                "label":"Correct matching image Tags before removing Other Names",
            },
        )]
    finally:
        page._active_tag_editor_dialog=None
        editor.close(); page.close(); app.processEvents()


def test_real_tag_details_conflict_handoff_waits_for_close_gate(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QApplication,QMessageBox

    app=QApplication.instance() or QApplication([])
    page,tag_path,_module=_knowledge_page(monkeypatch,tmp_path,tag_count=2)
    page.show(); app.processEvents()
    tag=next(iter(page.tags.tags.values()))
    before=tag_path.read_bytes(); emitted=[]; questions=[]; saves=[]
    def record_handoff(action,scope):
        emitted.append((action,dict(scope),page._active_tag_editor_dialog))
    page.open_automation.connect(record_handoff)
    def staged_save(*_args,**_kwargs):
        saves.append(True)
        page._tag_save_pending=len(saves)==1
        return len(saves)>1
    monkeypatch.setattr(page,"_flush_tag_save",staged_save)
    def decline_discard(*_args,**_kwargs):
        questions.append(True)
        return QMessageBox.No
    monkeypatch.setattr(QMessageBox,"question",decline_discard)
    phase=["open"]; errors=[]; deadline=time.perf_counter()+8
    try:
        def drive():
            try:
                assert time.perf_counter()<deadline,phase[0]
                dialog=page._active_tag_editor_dialog
                if dialog is None or not dialog.isVisible():return
                if phase[0]=="open":
                    index=next(
                        index for index in range(page.tag_editor_tabs.count())
                        if page.tag_editor_tabs.tabText(index)=="Relationships"
                    )
                    page.tag_editor_tabs.setCurrentIndex(index)
                    assert page.tag_manage_constraints.isVisible()
                    phase[0]="blocked"
                    page.tag_manage_constraints.click()
                elif phase[0]=="blocked":
                    assert questions==[True] and saves==[True]
                    assert not emitted and dialog.isVisible()
                    phase[0]="retry"
                    page.tag_manage_constraints.click()
                elif phase[0]=="retry":
                    phase[0]="done"; driver.stop()
            except BaseException as error:
                errors.append(f"{phase[0]}: {type(error).__name__}: {error}")
                driver.stop()
                if page._active_tag_editor_dialog is not None:
                    page._active_tag_editor_dialog.request_close=None
                    page._active_tag_editor_dialog.reject()
        driver=QTimer(page); driver.setInterval(20); driver.timeout.connect(drive)
        driver.start(); page._open_tag_details(
            tag.id,initial_tab="Relationships",initial_relationship_task="Meaning Links",
        ); driver.stop()
        assert not errors,"\n".join(errors)
        assert phase[0]=="retry" or phase[0]=="done"
        assert saves==[True,True]
        assert emitted==[(
            "conflicts.guided_checks",
            {"tag_id":tag.id,"origin":"tag_details"},
            None,
        )]
        assert tag_path.read_bytes()==before
    finally:
        page.close(); app.processEvents()


def test_real_modal_tag_details_shows_alias_removal_review(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtCore import QTimer
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication,QDialog,QPushButton
    from core import TagAliasChange

    app=QApplication.instance() or QApplication([])
    page,_,_knowledge_module=_knowledge_page(monkeypatch,tmp_path,tag_count=2)
    index=page.tag_model.index(0,0)
    tag=page.tags.tags[page.tag_model.stable_id(index)]
    page._tag_alias_service.apply((TagAliasChange(
        tag.id,("old spelling",),source="test",reason="nested modal regression",
    ),))
    page.tags.load(); page._reload_tag_aliases()
    page.tag_list.setCurrentIndex(index); page.show_tag(index)
    page.show(); app.processEvents()
    seen=[]; errors=[]; opened=[]
    page.open_dataset.connect(
        lambda action,scope:opened.append((action,dict(scope)))
    )

    def choose_matching():
        try:
            review=next((
                widget for widget in app.topLevelWidgets()
                if isinstance(widget,QDialog)
                and widget.windowTitle()=="Review Other Names"
                and widget.isVisible()
            ),None)
            if review is None:
                QTimer.singleShot(10,choose_matching)
                return
            seen.append((review.parent(),review.isVisible()))
            next(
                button for button in review.findChildren(QPushButton)
                if button.text().startswith("Review Matching Images")
            ).click()
        except BaseException as error:
            errors.append(error)
            for widget in app.topLevelWidgets():
                if isinstance(widget,QDialog) and widget.isVisible():widget.reject()

    def remove_alias():
        try:
            QTimer.singleShot(10,choose_matching)
            next(
                button for button in page.tag_aliases.findChildren(QPushButton)
                if button.text()=="Remove" and "old spelling" in button.toolTip()
            ).click()
        except BaseException as error:
            errors.append(error)
            for widget in app.topLevelWidgets():
                if isinstance(widget,QDialog) and widget.isVisible():widget.reject()

    def stop_if_stuck():
        errors.append(AssertionError(
            "Nested modal did not finish: "+", ".join(
                widget.windowTitle() for widget in app.topLevelWidgets()
                if isinstance(widget,QDialog) and widget.isVisible()
            )
        ))
        for widget in app.topLevelWidgets():
            if isinstance(widget,QDialog) and widget.isVisible():widget.reject()

    watchdog=QTimer(); watchdog.setSingleShot(True)
    watchdog.timeout.connect(stop_if_stuck)
    QTimer.singleShot(0,remove_alias); watchdog.start(10000)
    try:
        page._show_tag_editor_dialog(f"Edit SDXL Tag — {tag.display}")
        app.processEvents()
        watchdog.stop()
        # The accepted modal schedules its matching-image handoff separately.
        deadline=time.perf_counter()+1.0
        while not opened and not errors and time.perf_counter()<deadline:
            QTest.qWait(10); app.processEvents()
        assert not errors
        assert len(seen)==1
        assert isinstance(seen[0][0],QDialog) and seen[0][1]
        assert page.tag_aliases.values()==("old spelling",)
        assert opened and opened[0][0]=="dataset.image_facts.update_matching"
    finally:
        watchdog.stop()
        page.close(); app.processEvents()


def test_selected_tag_category_reuses_current_identity_and_resolves_typed_text(tmp_path):
    from types import SimpleNamespace
    from unittest.mock import Mock
    from PySide6.QtWidgets import QApplication, QComboBox
    from core.category_registry import CategoryRecord, CategoryRegistry
    from qt_app.knowledge_page import KnowledgePage

    app=QApplication.instance() or QApplication([])
    categories=CategoryRegistry(tmp_path/"defaults.json",tmp_path/"categories.json")
    categories.categories={
        key:CategoryRecord(id=key,name="Same label") for key in ("first","second")
    }
    combo=QComboBox(); combo.setEditable(True)
    combo.addItem("Same label","first")
    combo.addItem("Same label","second")
    combo.setCurrentIndex(1)
    lookup=Mock(wraps=categories.find_id_by_label)
    categories.find_id_by_label=lookup
    page=SimpleNamespace(tag_category=combo,categories=categories,
                         _active_category_resolver=lambda:categories)
    try:
        for _ in range(100):
            assert KnowledgePage._selected_category_id(page)=="second"
        lookup.assert_not_called()
        combo.setEditText("")
        assert KnowledgePage._selected_category_id(page)==""
        lookup.assert_not_called()
        combo.setEditText("Missing category")
        assert KnowledgePage._selected_category_id(page)==""
        lookup.assert_called_once_with("Missing category")
        combo.setEditText(" same LABEL ")
        assert KnowledgePage._selected_category_id(page)=="second"
        # Authority adoption can replace categories while retaining the combo.
        categories.categories={"replacement":CategoryRecord(id="replacement",name="Same label")}
        assert KnowledgePage._selected_category_id(page)=="replacement"
        # A retained ID with a changed path must also use current authority.
        categories.categories["second"]=CategoryRecord(id="second",name="Renamed category")
        assert KnowledgePage._selected_category_id(page)=="replacement"
        combo.setEditText("Renamed category")
        assert KnowledgePage._selected_category_id(page)=="second"
    finally:
        combo.close(); combo.deleteLater(); app.processEvents()
