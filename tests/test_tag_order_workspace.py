from __future__ import annotations

import json
import time
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from core import (
    CategoryRegistry,TagDatabase,TagOrderWorkspaceSession,TagRecord,
    affected_order_projection_paths,
)


def _workspace(tmp_path, categories):
    defaults=tmp_path/"defaults.json"
    user_categories=tmp_path/"categories.json"
    tags_path=tmp_path/"tags.json"
    defaults.write_text(json.dumps({"schema_version":3,"categories":categories}),encoding="utf-8")
    registry=CategoryRegistry(defaults,user_categories)
    tags=TagDatabase(tags_path); tags.apply_category_ordering(registry)
    return registry,tags


def test_staged_tag_move_is_undoable_and_restores_inheritance(tmp_path):
    categories,tags=_workspace(tmp_path,[
        {"id":"appearance","name":"Appearance","ordering":{"group":"subject_traits","priority":500,"reviewed":True}},
    ])
    for name in ("blue eyes","green eyes","red eyes"):
        tags.add_known_tag(name,category="appearance")
    tags.save(); original=tags_path=(tmp_path/"tags.json").read_bytes()
    session=TagOrderWorkspaceSession(tags,categories)

    red=tags.find("red eyes")
    session.move_tag(red.id,0)
    assert session.has_changes
    assert session.tag_order("appearance")[0].display=="red eyes"
    assert (tmp_path/"tags.json").read_bytes()==original
    assert session.undo()
    assert [item.display for item in session.tag_order("appearance")]==["blue eyes","green eyes","red eyes"]
    assert session.redo()
    session.restore_tag_inheritance(red.id)
    assert [item.display for item in session.tag_order("appearance")]==["blue eyes","green eyes","red eyes"]


def test_category_move_renumbers_only_bounded_siblings(tmp_path):
    categories,tags=_workspace(tmp_path,[
        {"id":"appearance","name":"Appearance","ordering":{"group":"subject_traits","priority":500,"reviewed":True}},
        {"id":"eyes","name":"Eyes","parent_id":"appearance"},
        {"id":"hair","name":"Hair","parent_id":"appearance"},
        {"id":"ears","name":"Ears","parent_id":"appearance"},
        {"id":"scene","name":"Scene","ordering":{"group":"scene","priority":200,"reviewed":True}},
    ])
    session=TagOrderWorkspaceSession(tags,categories)
    session.move_category("hair",0)
    assert [item.id for item in session.category_order("subject_traits",parent_id="appearance")]==["hair","ears","eyes"]
    impact=session.impact()
    assert "scene" not in impact.changed_categories
    assert set(impact.changed_categories)<= {"hair","ears","eyes"}


def test_cross_group_move_requires_explicit_confirmation(tmp_path):
    categories,tags=_workspace(tmp_path,[
        {"id":"appearance","name":"Appearance","ordering":{"group":"subject_traits","priority":500,"reviewed":True}},
    ])
    record=tags.add_known_tag("blue eyes",category="appearance"); tags.save()
    session=TagOrderWorkspaceSession(tags,categories)
    with pytest.raises(PermissionError):
        session.move_tag(record.id,0,target_group="scene")
    session.move_tag(record.id,0,target_group="scene",confirm_cross_group=True)
    assert session.tag_order("appearance")[0].ordering.group=="scene"


def test_filtered_tag_batch_moves_as_one_undoable_block(tmp_path):
    categories,tags=_workspace(tmp_path,[
        {"id":"appearance","name":"Appearance","ordering":{"group":"subject_traits","priority":500,"reviewed":True}},
    ])
    for name in ("alpha eyes","hidden hat","omega eyes","zebra scarf"):
        tags.add_known_tag(name,category="appearance")
    tags.save(); session=TagOrderWorkspaceSession(tags,categories)
    selected=[tags.find("alpha eyes").id,tags.find("omega eyes").id]
    session.move_tags(selected,2)
    assert [row.display for row in session.tag_order("appearance")]==["hidden hat","zebra scarf","alpha eyes","omega eyes"]
    assert all(session._state.tags[tag_id].ordering.provenance[-1]["batch_size"]==2 for tag_id in selected)
    assert session.undo()
    assert [row.display for row in session.tag_order("appearance")]==["alpha eyes","hidden hat","omega eyes","zebra scarf"]
    assert not session.can_undo


def test_copy_on_write_history_keeps_nonoverlapping_category_edits_exact(tmp_path):
    categories,tags=_workspace(tmp_path,[
        {"id":"appearance","name":"Appearance","description":"Saved root","ordering":{"group":"subject_traits","priority":500,"reviewed":True}},
        {"id":"eyes","name":"Eyes","parent_id":"appearance","description":"Saved child"},
    ])
    session=TagOrderWorkspaceSession(tags,categories)
    session.update_category("eyes",name="Eyes",parent_id="appearance",description="First staged edit")
    session.update_category("appearance",name="Appearance",parent_id=None,description="Second staged edit")

    assert session.undo()
    assert session.get("appearance").description=="Saved root"
    assert session.get("eyes").description=="First staged edit"
    assert session.undo()
    assert session.get("eyes").description=="Saved child"
    assert not session.has_changes
    assert session.redo() and session.redo()
    assert session.get("appearance").description=="Second staged edit"
    assert session.get("eyes").description=="First staged edit"


def test_category_dependency_scope_stays_bounded_for_twenty_thousand_tags(tmp_path):
    categories,tags=_workspace(tmp_path,[
        {"id":"appearance","name":"Appearance","ordering":{"group":"subject_traits","priority":500,"reviewed":True}},
        {"id":"eyes","name":"Eyes","parent_id":"appearance"},
    ])
    tags.tags={
        f"bulk_{index}":TagRecord(
            id=f"bulk_{index}",display=f"bulk tag {index:05d}",
            category="eyes",
        )
        for index in range(20_000)
    }
    tags._rebuild_lookup()
    session=TagOrderWorkspaceSession(tags,categories)
    record=session.get("eyes")

    started=time.perf_counter()
    session.update_category(
        record.id,name=record.name,parent_id=record.parent_id,
        base_tag_id="bulk_0",base_tag_policy="own",
    )
    elapsed=time.perf_counter()-started

    assert len(session._state.actions[-1]["dependency_tag_ids"])==20_000
    assert elapsed<1.0
    assert session.undo()
    assert not session.has_changes
    assert session.effective_base_tag("eyes")==('',None,'inherit')


def test_category_batch_requires_one_shared_sibling_scope(tmp_path):
    categories,tags=_workspace(tmp_path,[
        {"id":"appearance","name":"Appearance","ordering":{"group":"subject_traits","priority":500,"reviewed":True}},
        {"id":"eyes","name":"Eyes","parent_id":"appearance"},
        {"id":"hair","name":"Hair","parent_id":"appearance"},
        {"id":"ears","name":"Ears","parent_id":"appearance"},
        {"id":"scene","name":"Scene","ordering":{"group":"scene","priority":200,"reviewed":True}},
    ])
    session=TagOrderWorkspaceSession(tags,categories)
    session.move_categories(("ears","hair"),1)
    assert [row.id for row in session.category_order("subject_traits",parent_id="appearance")]==["eyes","ears","hair"]
    with pytest.raises(ValueError,match="share one parent"):
        session.move_categories(("eyes","scene"),0)


def test_default_user_layering_survives_move_and_restore(tmp_path):
    categories,tags=_workspace(tmp_path,[
        {"id":"appearance","name":"Appearance","ordering":{"group":"subject_traits","priority":500,"reviewed":True}},
        {"id":"eyes","name":"Eyes","parent_id":"appearance","ordering":{"group":"subject_traits","priority":525,"reviewed":True}},
    ])
    session=TagOrderWorkspaceSession(tags,categories)
    session.move_category("eyes",0)
    assert session._category_effective("eyes")[:2]==("subject_traits",500)
    session.restore_category_inheritance("eyes")
    assert session._category_effective("eyes")[:2]==("subject_traits",525)
    session.save()
    restored=CategoryRegistry(categories.default_path,categories.user_path)
    assert restored.effective_ordering("eyes")[:2]==("subject_traits",525)


def test_save_round_trips_neighbor_provenance_and_recovery_manifest(tmp_path):
    categories,tags=_workspace(tmp_path,[
        {"id":"appearance","name":"Appearance","ordering":{"group":"subject_traits","priority":500,"reviewed":True}},
    ])
    for name in ("blue eyes","green eyes","red eyes"):
        tags.add_known_tag(name,category="appearance")
    tags.save()
    session=TagOrderWorkspaceSession(tags,categories)
    session.move_tag(tags.find("red eyes").id,0)
    result=session.save(affected_image_paths=(str(tmp_path/"one.png"),))

    restored=TagDatabase(tags.path)
    moved=restored.find("red eyes")
    assert moved.ordering.reviewed
    assert moved.ordering.provenance[-1]["source"]=="tag_order_workspace"
    assert result.backup_directory.joinpath("recovery.json").exists()
    assert json.loads(result.backup_directory.joinpath("recovery.json").read_text(encoding="utf-8"))["status"]=="complete"
    assert result.impact.affected_images==1
    assert not session.has_changes


def test_impact_finds_alias_aware_indexed_projection_consumers(tmp_path):
    categories,tags=_workspace(tmp_path,[
        {"id":"appearance","name":"Appearance","ordering":{"group":"subject_traits","priority":500,"reviewed":True}},
    ])
    blue=tags.add_known_tag("blue eyes",category="appearance"); blue.aliases=["azure eyes"]
    tags.add_known_tag("red eyes",category="appearance"); tags.save()
    session=TagOrderWorkspaceSession(tags,categories); session.move_tag(blue.id,1); base=session.impact()
    images=[
        SimpleNamespace(path=tmp_path/"alias.png",tags=["azure eyes"]),
        SimpleNamespace(path=tmp_path/"other.png",tags=["green hair"]),
        SimpleNamespace(path=tmp_path/"alias.png",tags=["blue eyes"]),
    ]
    paths=affected_order_projection_paths(base,session._state.tags,images)
    impact=session.impact(organization_depends_on_order=True,affected_image_paths=paths)
    assert paths==(str(tmp_path/"alias.png"),)
    assert impact.affected_tag_ids==(blue.id,)
    assert impact.affected_images==1 and impact.captions_may_be_stale and impact.metadata_may_be_stale
    assert impact.organization_affected


def test_save_refuses_to_overwrite_external_knowledge_change(tmp_path):
    categories,tags=_workspace(tmp_path,[
        {"id":"appearance","name":"Appearance","ordering":{"group":"subject_traits","priority":500,"reviewed":True}},
    ])
    for name in ("blue eyes","red eyes"):
        tags.add_known_tag(name,category="appearance")
    tags.save(); session=TagOrderWorkspaceSession(tags,categories); session.move_tag(tags.find("red eyes").id,0)
    external=TagDatabase(tags.path); external.find("blue eyes").notes="Concurrent category/tag detail edit"; external.save()
    with pytest.raises(RuntimeError,match="changed after this order was opened"):
        session.save()
    assert TagDatabase(tags.path).find("blue eyes").notes=="Concurrent category/tag detail edit"


def test_pending_transaction_is_restored_before_next_workspace(tmp_path):
    categories,tags=_workspace(tmp_path,[])
    tags.path.write_text('{"schema_version":4,"tags":[],"merge_rules":[]}\n',encoding="utf-8")
    backup=tmp_path/"backups"/"tag-order"/"interrupted"; backup.mkdir(parents=True)
    backup.joinpath("0_categories.json").write_text('{"schema_version":3,"categories":[]}\n',encoding="utf-8")
    backup.joinpath("1_tags.json").write_text(tags.path.read_text(encoding="utf-8"),encoding="utf-8")
    categories.user_path.write_text('{"broken":true}\n',encoding="utf-8")
    manifest={"status":"pending","files":[
        {"target":str(categories.user_path.resolve()),"backup":"0_categories.json","existed":True},
        {"target":str(tags.path.resolve()),"backup":"1_tags.json","existed":True},
    ]}
    backup.joinpath("recovery.json").write_text(json.dumps(manifest),encoding="utf-8")
    restored=TagOrderWorkspaceSession.recover_interrupted(tmp_path)
    assert restored==[backup]
    assert json.loads(categories.user_path.read_text(encoding="utf-8"))["categories"]==[]
    assert json.loads(backup.joinpath("recovery.json").read_text(encoding="utf-8"))["status"]=="restored"


def test_dialog_loads_tags_on_expansion_and_stages_button_moves(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    from qt_app import tag_order_dialog
    from qt_app.tag_order_dialog import TagOrderWorkspace

    app=QApplication.instance() or QApplication([])
    categories,tags=_workspace(tmp_path,[
        {"id":"appearance","name":"Appearance","ordering":{"group":"subject_traits","priority":500,"reviewed":True}},
    ])
    for name in ("blue eyes","green eyes","red eyes"):
        tags.add_known_tag(name,category="appearance")
    tags.save(); original=tags.path.read_bytes(); indexed=SimpleNamespace(all_records=lambda:[SimpleNamespace(path=tmp_path/"red.png",tags=["red eyes"]),SimpleNamespace(path=tmp_path/"other.png",tags=["green hair"])])
    settings=SimpleNamespace(organization_profile={"levels":["rating"],"depends_on_tag_order":True})
    announcements=Mock(); monkeypatch.setattr(tag_order_dialog,"announce_accessibly",announcements)
    dialog=TagOrderWorkspace(tags,categories,settings=settings,image_index_provider=lambda:indexed); dialog.show(); app.processEvents()
    try:
        assert dialog.search.accessibleName()=="Search caption sequence"
        assert "overrides" in dialog.overrides.accessibleName().casefold()
        assert dialog.search.nextInFocusChain() is dialog.overrides
        assert dialog.overrides.nextInFocusChain() is dialog.tree
        assert "Alt+I" in dialog.inherit.accessibleDescription()
        lane=next(dialog.tree.topLevelItem(index) for index in range(dialog.tree.topLevelItemCount()) if dialog.tree.topLevelItem(index).data(0,Qt.UserRole)==("group","subject_traits"))
        assert lane.text(0)=="Subject traits output group · 1 category"
        assert lane.text(1)==""
        assert lane.isFirstColumnSpanned()
        lane.setExpanded(True); category=lane.child(0); assert category.childCount()==0
        assert category.text(0)=="Appearance"
        assert category.text(1)=="Top-level category"
        category.setExpanded(True); app.processEvents(); assert category.childCount()==3
        assert category.child(0).text(1)==""
        assert category.child(0).toolTip(0)=="blue eyes\nCategory: Appearance"
        red=category.child(2); assert red.text(0)=="red eyes"
        assert red.data(0,Qt.AccessibleTextRole)=="SDXL Tag red eyes; category Appearance; position source Inherited"
        dialog.tree.setCurrentItem(red); dialog.tree.setFocus(); QTest.keyClick(dialog.tree,Qt.Key_Tab); app.processEvents()
        assert app.focusWidget() is dialog.move_buttons["start"]
        dialog.move_buttons["start"].click(); app.processEvents()
        assert dialog.session.tag_order("appearance")[0].display=="red eyes"
        assert announcements.call_count>=1
        lane=next(dialog.tree.topLevelItem(index) for index in range(dialog.tree.topLevelItemCount()) if dialog.tree.topLevelItem(index).data(0,Qt.UserRole)==("group","subject_traits"))
        assert lane.isExpanded() and lane.child(0).isExpanded()
        assert dialog.tree.currentItem().text(0)=="red eyes"
        assert tags.path.read_bytes()==original
        assert dialog.undo_button.isEnabled() and dialog.save_button.isEnabled()
        impact=dialog._impact(); assert impact.affected_image_paths==(str(tmp_path/"red.png"),) and impact.affected_images==1
        assert not impact.organization_affected
        dialog.image_index_provider=lambda:SimpleNamespace(all_records=lambda:(_ for _ in ()).throw(OSError("index unavailable")))
        assert dialog._impact().affected_images is None
        QTest.keyClick(dialog,Qt.Key_I,Qt.AltModifier); app.processEvents()
        assert not dialog.session._state.tags[tags.find("red eyes").id].ordering.reviewed
        assert "restored inherited category order" in dialog.status.text()
    finally:
        dialog.session.reset(); dialog.close(); app.processEvents()


def test_workspace_moves_filtered_selection_together_and_preserves_it(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    from qt_app.tag_order_dialog import TagOrderWorkspace

    app=QApplication.instance() or QApplication([])
    categories,tags=_workspace(tmp_path,[
        {"id":"appearance","name":"Appearance","ordering":{"group":"subject_traits","priority":500,"reviewed":True}},
    ])
    for name in ("alpha eyes","hidden hat","omega eyes","zebra scarf"):
        tags.add_known_tag(name,category="appearance")
    tags.save(); workspace=TagOrderWorkspace(tags,categories); workspace.show(); workspace.search.setText("eyes"); app.processEvents()
    try:
        lane=next(workspace.tree.topLevelItem(index) for index in range(workspace.tree.topLevelItemCount()) if workspace.tree.topLevelItem(index).data(0,Qt.UserRole)==("group","subject_traits"))
        category=lane.child(0); assert category.childCount()==2
        alpha,omega=category.child(0),category.child(1)
        workspace.tree.setCurrentItem(alpha); omega.setSelected(True); app.processEvents()
        assert len(workspace.tree.selectedItems())==2
        assert "2 SDXL Tags selected" in workspace.status.text() and "Appearance" in workspace.status.text()
        QTest.keyClick(workspace,Qt.Key_End,Qt.AltModifier); app.processEvents()
        assert [row.display for row in workspace.session.tag_order("appearance")]==["hidden hat","zebra scarf","alpha eyes","omega eyes"]
        assert {item.text(0) for item in workspace.tree.selectedItems()}=={"alpha eyes","omega eyes"}
        assert "2 SDXL Tags" in workspace.status.text() and "positions 1 and 3" in workspace.status.text() and "positions 3–4" in workspace.status.text()
        assert workspace.status.accessibleName()==workspace.status.text()
        workspace.undo_button.click(); app.processEvents()
        assert [row.display for row in workspace.session.tag_order("appearance")]==["alpha eyes","hidden hat","omega eyes","zebra scarf"]
        workspace.search.clear(); app.processEvents()
        lane=next(workspace.tree.topLevelItem(index) for index in range(workspace.tree.topLevelItemCount()) if workspace.tree.topLevelItem(index).data(0,Qt.UserRole)==("group","subject_traits")); lane.setExpanded(True); category=lane.child(0); category.setExpanded(True); app.processEvents()
        items={category.child(index).text(0):category.child(index) for index in range(category.childCount())}; alpha=items["alpha eyes"]; omega=items["omega eyes"]; zebra=items["zebra scarf"]
        workspace.tree.clearSelection(); workspace.tree.setCurrentItem(alpha); omega.setSelected(True); workspace._drop(alpha,zebra); app.processEvents()
        assert [row.display for row in workspace.session.tag_order("appearance")]==["hidden hat","alpha eyes","omega eyes","zebra scarf"]
        assert "from positions 1 and 3 to positions 2–3" in workspace.status.text()
        workspace.undo_button.click(); app.processEvents()
        lane=next(workspace.tree.topLevelItem(index) for index in range(workspace.tree.topLevelItemCount()) if workspace.tree.topLevelItem(index).data(0,Qt.UserRole)==("group","subject_traits")); category=lane.child(0); alpha=category.child(0)
        workspace.tree.clearSelection(); workspace.tree.setCurrentItem(category); alpha.setSelected(True); app.processEvents()
        assert not any(button.isEnabled() for button in workspace.move_buttons.values())
    finally:
        workspace.session.reset(); workspace.close(); app.processEvents()


@pytest.mark.parametrize("accept", [False, True])
@pytest.mark.parametrize("kind", ["category", "tag"])
@pytest.mark.parametrize("after", [False, True])
def test_relative_drop_between_output_groups_confirms_and_preserves_membership(
    monkeypatch, tmp_path, accept, kind, after,
):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtCore import QMimeData, QPointF, Qt
    from PySide6.QtGui import QDropEvent
    from PySide6.QtWidgets import QAbstractItemView
    from PySide6.QtWidgets import QApplication
    from qt_app import tag_order_dialog

    app = QApplication.instance() or QApplication([])
    categories, tags = _workspace(tmp_path, [
        {"id": "image", "name": "Image", "ordering": {"group": "other", "priority": 100, "reviewed": True}},
        {"id": "censorship", "name": "Censorship", "parent_id": "image"},
        {"id": "quality", "name": "Quality", "parent_id": "image", "ordering": {"group": "image_style", "priority": 950, "reviewed": True}},
        {"id": "attribution", "name": "Attribution", "parent_id": "image", "ordering": {"group": "image_style", "priority": 900, "reviewed": True}},
    ])
    source = tags.add_known_tag("censored", category="censorship")
    first = tags.add_known_tag("quality marker", category="censorship")
    target = tags.add_known_tag("credit marker", category="censorship")
    for record, priority in ((first, 950), (target, 900)):
        record.ordering.group = "image_style"
        record.ordering.priority = priority
        record.ordering.reviewed = True
    tags.save()
    original = tags.path.read_bytes()
    session = TagOrderWorkspaceSession(tags, categories)
    workspace = tag_order_dialog.TagOrderWorkspace(tags, categories, session=session)
    workspace.resize(1120, 720)
    workspace.show()
    app.processEvents()
    confirmations = []
    def confirm(_parent, _title, text):
        confirmations.append(text)
        return tag_order_dialog.QMessageBox.Yes if accept else tag_order_dialog.QMessageBox.No
    monkeypatch.setattr(tag_order_dialog.QMessageBox, "question", confirm)
    monkeypatch.setattr(tag_order_dialog.QMessageBox, "information", lambda *args: None)
    source_key = (kind, "censorship" if kind == "category" else source.id)
    target_key = (kind, "attribution" if kind == "category" else target.id)
    try:
        workspace.select_key(target_key)
        workspace.select_key(source_key)
        target_item = workspace._find_item(target_key)
        workspace.tree.scrollToItem(target_item)
        monkeypatch.setattr(workspace.tree, "dropIndicatorPosition", lambda: (
            QAbstractItemView.BelowItem if after else QAbstractItemView.AboveItem
        ))
        event = QDropEvent(
            QPointF(workspace.tree.visualItemRect(target_item).center()),
            Qt.MoveAction, QMimeData(), Qt.LeftButton, Qt.NoModifier,
        )
        workspace.tree.dropEvent(event)
        assert len(confirmations) == 1
        assert "Image style" in confirmations[0]
        assert session.has_changes is accept
        assert tags.path.read_bytes() == original
        assert not categories.user_path.exists()
        assert session._state.categories["censorship"].parent_id == "image"
        assert session._state.tags[source.id].category == "censorship"
        if accept:
            if kind == "category":
                expected = ["quality", "attribution", "censorship"] if after else ["quality", "censorship", "attribution"]
                assert [row.id for row in session.category_order("image_style", parent_id="image")] == expected
            else:
                expected = [first.id, target.id, source.id] if after else [first.id, source.id, target.id]
                assert [row.id for row in session.tag_order("censorship")] == expected
            moved = workspace._find_item(source_key)
            assert moved.isSelected()
            assert workspace.tree.visualItemRect(moved).isValid()
            assert session.undo() and not session.has_changes
            assert not session.can_undo
            assert session.redo()
            session.save()
            categories.load()
            tags.load()
            tags.apply_category_ordering(categories)
            restored = TagOrderWorkspaceSession(tags, categories)
            actual = (restored.category_order("image_style", parent_id="image")
                      if kind == "category" else restored.tag_order("censorship"))
            assert [row.id for row in actual] == expected
    finally:
        workspace.close()
        app.processEvents()


def test_category_drop_keeps_parent_boundary_and_reports_no_change(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    from qt_app import tag_order_dialog

    app = QApplication.instance() or QApplication([])
    categories, tags = _workspace(tmp_path, [
        {"id": "image", "name": "Image", "ordering": {"group": "other", "priority": 100, "reviewed": True}},
        {"id": "censorship", "name": "Censorship", "parent_id": "image"},
        {"id": "effects", "name": "Effects", "ordering": {"group": "other", "priority": 150, "reviewed": True}},
        {"id": "shadow", "name": "Shadow", "parent_id": "effects"},
    ])
    workspace = tag_order_dialog.TagOrderWorkspace(tags, categories)
    confirmation = Mock()
    monkeypatch.setattr(tag_order_dialog.QMessageBox, "question", confirmation)
    try:
        workspace.select_key(("category", "censorship"))
        workspace._drop(workspace._find_item(("category", "censorship")), workspace._find_item(("category", "shadow")))
        assert workspace.status.text() == "Not moved: choose a row with the same Parent category."
        assert workspace.status.accessibleName() == workspace.status.text()
        assert workspace.session.get("censorship").parent_id == "image"
        assert not workspace.session.has_changes
        assert not workspace.session.can_undo
        confirmation.assert_not_called()
        workspace._move("start")
        assert "Already at this end" in workspace.status.text()
        assert not workspace.session.has_changes
    finally:
        workspace.close()
        app.processEvents()


def test_caption_and_metadata_projection_handoffs_remain_separate(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from qt_app.dataset_page import _ProjectionBatchDialog

    app=QApplication.instance() or QApplication([])
    differences={
        "txt":SimpleNamespace(will_write=True,available=True,error="",summary="txt: will change"),
        "metadata":SimpleNamespace(will_write=True,available=True,error="",summary="metadata: will change"),
    }
    preview=SimpleNamespace(image=tmp_path/"image.png",difference=lambda target:differences[target])
    captions=_ProjectionBatchDialog([preview],[],[],preferred_targets=("txt",)); metadata=_ProjectionBatchDialog([preview],[],[],preferred_targets=("metadata",))
    try:
        assert captions.targets()==("txt",)
        assert metadata.targets()==("metadata",)
    finally:
        captions.close(); metadata.close(); app.processEvents()
