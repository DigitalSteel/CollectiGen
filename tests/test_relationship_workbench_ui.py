from __future__ import annotations


def test_batch_failure_does_not_claim_rollback_or_drop_prior_undo(tmp_path,monkeypatch):
    from PySide6.QtWidgets import QDialog
    import qt_app.relationship_workbench as module
    app,dialog,shirt,striped,_,_=_dialog(tmp_path,monkeypatch)
    previous=object(); dialog.last_result=previous
    plan=dialog.batch.plan_set_broader_tag((striped.id,),shirt.id)
    monkeypatch.setattr(module.RelationshipBatchPreviewDialog,"exec",lambda *_:QDialog.Accepted)
    def unconfirmed(*_a,**_k):raise RuntimeError("Synthetic receipt publication failure")
    monkeypatch.setattr(dialog.batch,"apply",unconfirmed)
    shown=[]
    monkeypatch.setattr(module.QMessageBox,"warning",lambda _owner,title,text:shown.append((title,text)))
    try:
        dialog.preview(plan)
        assert dialog.last_result is previous
        assert shown[-1][0]=="Batch completion not confirmed"
        assert "Nothing from this batch was kept" not in shown[-1][1]
        assert "recovery records and backups" in shown[-1][1]
        assert "Review the current saved state" in shown[-1][1]
    finally:
        dialog.close(); app.processEvents()


def _dialog(tmp_path, monkeypatch, *, initial_kind="", focus_tag_id=""):
    import shutil
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    from core.category_registry import CategoryRegistry
    from core.character_database import CharacterDatabase
    from core.paths import DEFAULTS_DIR
    from core.tag_database import TagDatabase
    import qt_app.relationship_workbench as workbench_module

    app = QApplication.instance() or QApplication([])
    workbench_defaults=tmp_path/"workbench-defaults"
    workbench_defaults.mkdir()
    for name in ("modifiers.json","concepts.json","conflicts.json"):
        shutil.copy2(DEFAULTS_DIR/name,workbench_defaults/name)
    (workbench_defaults/"relationships.json").write_text(
        '{"schema_version":1,"relationships":[]}\n',encoding="utf-8",
    )
    monkeypatch.setattr(workbench_module,"DEFAULTS_DIR",workbench_defaults)
    monkeypatch.setattr(
        workbench_module, "RELATIONSHIPS_PATH", tmp_path / "relationships.json",
    )
    knowledge = TagDatabase(tmp_path / "tags.json")
    shirt = knowledge.add_known_tag("shirt", category="clothing_tops")
    striped_shirt = knowledge.add_known_tag(
        "striped shirt", category="clothing_tops",
    )
    checked_shirt = knowledge.add_known_tag(
        "checked shirt", category="clothing_tops",
    )
    striped = knowledge.add_known_tag("striped", category="striped")
    knowledge.save()
    categories = CategoryRegistry(
        DEFAULTS_DIR / "categories.json", tmp_path / "categories.json",
    )
    dialog = workbench_module.RelationshipWorkspaceDialog(
        knowledge,
        categories,
        CharacterDatabase(tmp_path),
        initial_kind=initial_kind,
        focus_tag_id=focus_tag_id,
    )
    return app, dialog, shirt, striped_shirt, checked_shirt, striped


def test_relationship_workbench_has_five_task_sections_and_selection_first_scope(
    tmp_path, monkeypatch,
):
    app, dialog, _shirt, striped_shirt, _checked, _striped = _dialog(
        tmp_path, monkeypatch, focus_tag_id="striped_shirt",
    )
    dialog.show()
    app.processEvents()
    try:
        assert [
            dialog.tabs.tabText(index) for index in range(dialog.tabs.count())
        ] == [
            "Names && Meaning",
            "Reusable Details",
            "Compatibility",
            "Characters",
            "Migration && History",
        ]
        assert dialog.names_tab.scope.currentData() == "selected"
        assert dialog.names_tab.selected_ids() == (striped_shirt.id,)
        assert "1 selected Tag" in dialog.names_tab.selection_status.text()
        assert dialog.undo_button.isEnabled() is False
    finally:
        dialog.close()
        app.processEvents()


def test_relationship_workbench_explicit_all_filtered_scope_builds_one_batch(
    tmp_path, monkeypatch,
):
    app, dialog, shirt, _striped_shirt, _checked, _striped = _dialog(
        tmp_path, monkeypatch,
    )
    dialog.show()
    app.processEvents()
    captured = []
    dialog.preview = captured.append
    try:
        tab = dialog.names_tab
        tab.search.setText("shirt")
        tab._filter()
        tab.scope.setCurrentIndex(tab.scope.findData("filtered"))
        tab.action.setCurrentIndex(tab.action.findData("broader"))
        tab.target.setCurrentIndex(tab.target.findData(shirt.id))

        tab._preview()

        assert len(captured) == 1
        assert len(captured[0].rows) == 3
        assert len(captured[0].changed_rows) == 2
        assert len(captured[0].unchanged_rows) == 0
        assert len(captured[0].held_rows) == 1
        assert "all 3 filtered Tags" in tab.selection_status.text()
    finally:
        dialog.close()
        app.processEvents()


def test_reusable_batch_accepts_category_branches_and_exact_values_inline(
    tmp_path, monkeypatch,
):
    app, dialog, shirt, _striped_shirt, _checked, striped = _dialog(
        tmp_path, monkeypatch,
    )
    dialog.show()
    app.processEvents()
    captured = []
    dialog.preview = captured.append
    try:
        dialog.tabs.setCurrentWidget(dialog.reusable_tab)
        tab = dialog.reusable_tab
        tab.focus_tag(shirt.id)
        tab.family.setCurrentIndex(tab.family.findData("modifier_pattern"))
        tab.mode.setCurrentIndex(tab.mode.findData("only"))
        tab.choices.set_values(("category:striped", f"tag:{striped.id}"))

        tab._preview()

        assert len(captured) == 1
        update = captured[0].payload[shirt.id]
        scope = next(
            item for item in update.value_scopes
            if item.family_id == "modifier_pattern"
        )
        assert scope.mode == "only"
        assert scope.category_ids == ("striped",)
        assert scope.value_ids == (striped.id,)
        assert tab.choices.isVisible()

        tab.action.setCurrentIndex(tab.action.findData("reset"))
        app.processEvents()
        assert not tab.family.isVisible()
        assert not tab.action_form.labelForField(tab.family).isVisible()
        assert not tab.mode.isVisible()
        assert not tab.action_form.labelForField(tab.mode).isVisible()
    finally:
        dialog.close()
        app.processEvents()


def test_compatibility_entrypoint_opens_correct_tab_and_keeps_focus(
    tmp_path, monkeypatch,
):
    from core.knowledge_relationships import SCOPED_CONSTRAINT

    app, dialog, _shirt, striped_shirt, _checked, _striped = _dialog(
        tmp_path,
        monkeypatch,
        initial_kind=SCOPED_CONSTRAINT,
        focus_tag_id="striped_shirt",
    )
    dialog.show()
    app.processEvents()
    try:
        assert dialog.tabs.currentWidget() is dialog.compatibility_tab
        assert dialog.compatibility_tab.selected_ids() == (striped_shirt.id,)
        assert "select several Tags" in dialog.compatibility_tab.view.accessibleDescription()
    finally:
        dialog.close()
        app.processEvents()


def test_modifier_role_entrypoint_opens_migration_report_directly(
    tmp_path, monkeypatch,
):
    from core.knowledge_relationships import MODIFIER_ROLE
    import qt_app.relationship_workbench as workbench_module

    opened=[]
    monkeypatch.setattr(
        workbench_module.RelationshipWorkspaceDialog,"review_migration",
        lambda self:opened.append(self),
    )
    app, dialog, *_records = _dialog(
        tmp_path,monkeypatch,initial_kind=MODIFIER_ROLE,
    )
    dialog.resize(1320,820); dialog.show(); app.processEvents()
    try:
        assert dialog.tabs.currentWidget() is dialog.migration_tab
        assert opened==[dialog]
        assert dialog.migration_tab.view.height()>0
    finally:
        dialog.close(); app.processEvents()


def test_relationship_workbench_keeps_large_tag_tables_bounded(tmp_path, monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    from core.category_registry import CategoryRegistry
    from core.character_database import CharacterDatabase
    from core.paths import DEFAULTS_DIR
    from core.tag_database import TagDatabase, TagRecord
    import qt_app.relationship_workbench as workbench_module

    app = QApplication.instance() or QApplication([])
    monkeypatch.setattr(
        workbench_module, "RELATIONSHIPS_PATH", tmp_path / "relationships.json",
    )
    knowledge = TagDatabase(tmp_path / "tags.json")
    knowledge.tags = {
        f"bulk_{index}": TagRecord(
            f"bulk_{index}", f"Bulk Tag {index:05d}", "other",
        )
        for index in range(20000)
    }
    knowledge._rebuild_lookup()
    knowledge.save()
    dialog = workbench_module.RelationshipWorkspaceDialog(
        knowledge,
        CategoryRegistry(
            DEFAULTS_DIR / "categories.json", tmp_path / "categories.json",
        ),
        CharacterDatabase(tmp_path),
    )
    dialog.show()
    app.processEvents()
    try:
        assert dialog.names_tab.model.total_count == 20000
        assert dialog.names_tab.model.rowCount() == 200
        assert dialog.reusable_tab.model.rowCount() == 200
        assert dialog.compatibility_tab.model.rowCount() == 200
    finally:
        dialog.close()
        app.processEvents()


def test_character_audit_hands_one_selected_record_to_its_focused_editor(
    tmp_path, monkeypatch,
):
    from PySide6.QtCore import QItemSelectionModel
    from core.knowledge_relationships import (
        CHARACTER_SOURCE, KnowledgeRelationship, RelationshipEndpoint,
    )
    from qt_app.components import IncrementalResultRow

    app, dialog, *_records = _dialog(tmp_path, monkeypatch)
    relationship = KnowledgeRelationship(
        "character.source.test",
        CHARACTER_SOURCE,
        (
            RelationshipEndpoint("character", "hero", "Hero"),
            RelationshipEndpoint("character_source", "series", "Series"),
        ),
    )
    dialog.relationship_by_id[relationship.id] = relationship
    dialog.characters_tab.set_rows((
        IncrementalResultRow(
            relationship.id, ("Hero → Series", "Character Source", "Active"),
        ),
    ))
    index = dialog.characters_tab.model.index(0, 0)
    dialog.characters_tab.view.selectionModel().select(
        index, QItemSelectionModel.ClearAndSelect | QItemSelectionModel.Rows,
    )

    dialog.characters_tab._open_record()

    assert dialog.review_character_kind == "character"
    assert dialog.review_character_id == "hero"
