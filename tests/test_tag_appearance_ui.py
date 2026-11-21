from __future__ import annotations

import json

import pytest


@pytest.fixture
def appearance_context(monkeypatch, tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    from core import CategoryRegistry, TagDatabase
    from core.paths import DEFAULTS_DIR
    import qt_app.tag_editor as tag_editor_module

    app = QApplication.instance() or QApplication([])
    monkeypatch.setattr(tag_editor_module, "USER_DATA_DIR", tmp_path)
    tag_editor_module.reset_default_tag_appearance_service()
    categories = CategoryRegistry(
        DEFAULTS_DIR / "categories.json", tmp_path / "categories.json"
    )
    tags = TagDatabase(tmp_path / "tags.json")
    general = tags.add_known_tag("blue eyes", category="appearance_eyes")
    general.notes = "Blue-colored irises visible in one or more eyes."
    explicit = tags.add_known_tag("revealing outfit", category="appearance_clothing")
    explicit.content_sensitivity.minimum_rating = "explicit"
    explicit.content_sensitivity.classification_status = "reviewed"
    return app, categories, tags, general, explicit, tag_editor_module


def _set_color(control, value):
    control.mode.setCurrentIndex(control.mode.findData("color"))
    control._mode_changed()
    control.color.setText(value)
    control._color_finished()


def test_colors_editor_saves_tag_category_and_rule_layers_with_undo(
    appearance_context,
):
    app, categories, tags, general, explicit, tag_editor_module = appearance_context
    from qt_app.tag_appearance_editor import TagAppearanceEditor

    editor = TagAppearanceEditor(
        tags, categories, tag_id=general.id, category_id=general.category
    )
    editor.show()
    app.processEvents()
    try:
        assert [editor.scope.itemData(index) for index in range(editor.scope.count())] == [
            "tag", "category", "rules"
        ]
        _set_color(editor.controls["background"], "#FFF4CC")
        editor.controls["text"].mode.setCurrentIndex(
            editor.controls["text"].mode.findData("auto")
        )
        editor.controls["text"]._mode_changed()
        saved = json.loads((editor.store.path).read_text(encoding="utf-8"))
        assert saved["tags"][general.id] == {
            "background": "#FFF4CC",
            "text": "auto",
        }
        assert "#FFF4CC" in editor.preview_chip.styleSheet()
        assert "safe automatic text" in editor.sources.text()

        editor.scope.setCurrentIndex(editor.scope.findData("category"))
        editor._scope_changed()
        _set_color(editor.controls["accent"], "#224466")
        assert editor.store.payload["categories"][general.category]["accent"] == "#224466"
        assert "currently affects 1 direct SDXL Tag" in editor.affected.text()

        editor.scope.setCurrentIndex(editor.scope.findData("rules"))
        editor._scope_changed()
        assert not editor.rule_empty.isHidden()
        assert editor.rule_list.isHidden()
        assert editor.rule_condition_host.isHidden()
        assert editor.colors_group.isHidden()
        assert editor.remove_rule.isHidden()
        assert editor.rule_up.isHidden()
        assert editor.rule_down.isHidden()
        editor._add_rule()
        assert editor.rule_empty.isHidden()
        assert not editor.rule_list.isHidden()
        assert not editor.rule_condition_host.isHidden()
        assert not editor.colors_group.isHidden()
        assert not editor.remove_rule.isHidden()
        assert not editor.rule_up.isHidden()
        assert not editor.rule_down.isHidden()
        assert editor.rule_list.maximumHeight()==150
        editor.rule_sensitivity.setCurrentIndex(
            editor.rule_sensitivity.findData("explicit")
        )
        editor._rule_rating_changed()
        _set_color(editor.controls["text"], "#FF0000")
        rule = editor.store.payload["rules"][0]
        assert rule["condition"] == {"kind": "sensitivity", "value": "explicit"}
        assert rule["style"]["text"] == "#FF0000"
        assert "currently affects 1 SDXL Tag" in editor.affected.text()
        assert editor.undo_button.isEnabled()

        revision = editor.store.revision
        editor.undo()
        assert editor.store.revision == revision + 1
        assert editor.store.payload["rules"][0]["style"]["text"] == "#808080"
        editor.redo()
        assert editor.store.payload["rules"][0]["style"]["text"] == "#FF0000"
    finally:
        editor.close()
        tag_editor_module.reset_default_tag_appearance_service()


def test_shared_chip_surfaces_resolve_the_same_profile_and_keep_outer_state(
    appearance_context,
):
    app, categories, tags, general, explicit, tag_editor_module = appearance_context
    from core import set_style_value
    from qt_app.tag_editor import TagChipEditor, TagPalette
    from qt_app.tag_relationship_editor import TagReferenceEditor

    store = tag_editor_module.default_tag_appearance_store()
    candidate = set_style_value(
        store.snapshot(), "tags", general.id, "background", "#102030"
    )
    candidate = set_style_value(candidate, "tags", general.id, "text", "#FFFFFF")
    store.save(candidate)
    tag_editor_module.refresh_all_tag_appearance_chips()

    collection = TagChipEditor(editable=False, selectable=True)
    collection.set_tags([general.display], tags, categories)
    palette = TagPalette(tags, categories)
    relationship = TagReferenceEditor(
        tags, categories, relation_label="Also Means"
    )
    relationship.set_values((general.id,))
    for widget in (collection, palette, relationship):
        widget.show()
    app.processEvents()
    try:
        collection_chip = collection._chips[0]
        palette_chip = next(
            chip for chip in palette._buttons if chip.stable_id == general.id
        )
        relationship_chip = relationship._chips[0]
        assert all(
            "#102030" in chip.styleSheet()
            for chip in (collection_chip, palette_chip, relationship_chip)
        )
        collection.select_values((general.display,))
        assert "border:3px solid" in collection_chip.styleSheet()
        assert "#102030" in collection_chip.styleSheet()
        assert "Category" in collection_chip.accessibleName()
        assert "Meaning & Usage: Blue-colored irises" in collection_chip.toolTip()
        assert "Category: Appearance" in collection_chip.toolTip()
        assert "Appearance:" not in collection_chip.toolTip()
        assert "Theme fallback" not in collection_chip.toolTip()
        assert "Text contrast:" not in collection_chip.toolTip()
    finally:
        for widget in (collection, palette, relationship):
            widget.close()
        tag_editor_module.reset_default_tag_appearance_service()


def test_shared_chip_tooltip_keeps_semantics_when_context_is_supplied(
    appearance_context,
):
    app, categories, tags, general, explicit, tag_editor_module = appearance_context
    from qt_app.tag_editor import TagChipEditor

    editor = TagChipEditor(editable=False, selectable=True)
    editor.set_tags(
        [general.display, explicit.display],
        tags,
        categories,
        tooltips={
            general.display: (
                "Status: Pending review\n"
                "Suggested by: example/model\n"
                "Evidence: AI Tag"
            ),
        },
    )
    editor.show(); app.processEvents()
    try:
        described = editor._chips[0].toolTip()
        assert "Meaning & Usage: Blue-colored irises" in described
        assert "Category: Appearance" in described
        assert "Status: Pending review" in described
        assert "Suggested by: example/model" in described
        assert described.count(general.display) == 1

        placeholder = editor._chips[1].toolTip()
        assert "Meaning & Usage: Not yet reviewed." in placeholder
        assert "Community-confirmed reusable vocabulary" not in placeholder

        editor.set_tags(
            [general.display],
            tags,
            categories,
            shared_category=(
                "Appearance → Eyes",
                "#336699",
                "Visible eye appearance.",
                "appearance_eyes",
            ),
        )
        shared = editor._chips[0].toolTip()
        assert "Meaning & Usage: Blue-colored irises" in shared
        assert "Category: Appearance → Eyes" in shared
        assert "Category description:" not in shared
        assert "Category description: Visible eye appearance." in editor._chips[0].accessibleDescription()
    finally:
        editor.close()
        tag_editor_module.reset_default_tag_appearance_service()


def test_colors_editor_reports_and_removes_stale_ids(appearance_context):
    app, categories, tags, general, explicit, tag_editor_module = appearance_context
    from core import set_style_value
    from qt_app.tag_appearance_editor import TagAppearanceEditor

    store = tag_editor_module.default_tag_appearance_store()
    store.save(set_style_value(
        store.snapshot(), "tags", "removed.tag.id", "border", "#123456"
    ))
    editor = TagAppearanceEditor(tags, categories, tag_id=general.id)
    editor.show()
    app.processEvents()
    try:
        assert "1 missing or deleted" in editor.stale.text()
        assert editor.remove_stale.isVisible()
        editor._remove_stale()
        assert "removed.tag.id" not in editor.store.payload["tags"]
        assert "No stale" in editor.stale.text()
    finally:
        editor.close()
        tag_editor_module.reset_default_tag_appearance_service()


def test_colors_authority_separates_exact_tag_from_shared_workspace(
    appearance_context,
):
    app, categories, tags, general, explicit, tag_editor_module = appearance_context
    from qt_app.tag_appearance_editor import TagAppearanceEditor, TagColorWorkspaceDialog

    editor = TagAppearanceEditor(
        tags, categories, tag_id=general.id, category_id=general.category,
        allowed_scopes=("tag",), show_global_tools=False,
    )
    requested = []
    editor.manage_global_requested.connect(requested.append)
    editor.show()
    app.processEvents()
    try:
        assert [editor.scope.itemData(index) for index in range(editor.scope.count())] == ["tag"]
        assert editor.scope_picker_host.isHidden()
        assert editor.global_handoff.isVisible()
        assert editor.manage_global_button.isVisible()
        assert editor.import_button.isHidden() and editor.export_button.isHidden()
        assert editor.stale.isHidden() and editor.remove_stale.isHidden()
        assert any(editor.status in binding.widgets for binding in editor._status_footer_bindings)
        editor.manage_global_button.click()
        assert requested == [general.category]
    finally:
        editor.close()

    dialog = TagColorWorkspaceDialog(
        tags, categories, category_id=general.category, initial_scope="category"
    )
    dialog.show()
    app.processEvents()
    try:
        assert dialog.windowTitle() == "Tag Encyclopedia Colors"
        assert dialog.category.currentData() == general.category
        assert [
            dialog.editor.scope.itemData(index)
            for index in range(dialog.editor.scope.count())
        ] == ["category", "rules"]
        assert dialog.editor.scope.findData("tag") == -1
        assert dialog.editor.import_button.isVisible()
        assert dialog.editor.export_button.isVisible()
        dialog.editor.set_scope("rules")
        assert dialog.editor.scope.currentData() == "rules"
        other = next(
            index for index in range(dialog.category.count())
            if dialog.category.itemData(index) != general.category
        )
        other_category = dialog.category.itemData(other)
        dialog.category.setCurrentIndex(other)
        app.processEvents()
        assert dialog.editor.category_id == other_category
        assert dialog.editor.scope.currentData() == "rules"
    finally:
        dialog.close()
        tag_editor_module.reset_default_tag_appearance_service()


def test_colors_editor_keeps_retryable_candidate_after_storage_failure(
    appearance_context, monkeypatch
):
    app, categories, tags, general, explicit, tag_editor_module = appearance_context
    from core import TagAppearanceError
    from qt_app.tag_appearance_editor import TagAppearanceEditor

    editor = TagAppearanceEditor(tags, categories, tag_id=general.id)
    real_save = editor.store.save
    attempts = {"count": 0}

    def fail_once(*args, **kwargs):
        attempts["count"] += 1
        if attempts["count"] == 1:
            raise TagAppearanceError("Synthetic stale-state failure")
        return real_save(*args, **kwargs)

    monkeypatch.setattr(editor.store, "save", fail_once)
    try:
        editor._color_changed("border", "#556677")
        assert editor._pending_candidate is not None
        assert "Not saved" in editor.status.text()
        assert not editor.retry.isHidden()
        editor._retry_save()
        assert editor._pending_candidate is None
        assert editor.store.payload["tags"][general.id]["border"] == "#556677"
        assert "after retry" in editor.status.text()
    finally:
        editor.close()
        tag_editor_module.reset_default_tag_appearance_service()


def test_rule_updates_from_authoritative_sensitivity_and_high_contrast_is_safe(
    appearance_context,
):
    app, categories, tags, general, explicit, tag_editor_module = appearance_context
    from core import new_sensitivity_rule, set_style_value
    from qt_app.tag_editor import TagChipEditor

    store = tag_editor_module.default_tag_appearance_store()
    candidate = set_style_value(
        store.snapshot(), "tags", general.id, "background", "#FFFFFF"
    )
    candidate = set_style_value(
        candidate, "tags", general.id, "text", "#EEEEEE"
    )
    rule = new_sensitivity_rule("explicit")
    rule["style"] = {"border": "#FF0000"}
    candidate["rules"] = [rule]
    store.save(candidate)
    chips = TagChipEditor(editable=False)
    chips.set_tags((general.display,), tags, categories)
    chip = chips._chips[0]
    try:
        assert "#FF0000" not in chip.styleSheet()
        general.content_sensitivity.minimum_rating = "explicit"
        general.content_sensitivity.classification_status = "reviewed"
        tag_editor_module.refresh_all_tag_appearance_chips()
        assert "#FF0000" in chip.styleSheet()

        app.setProperty("collectigenHighContrast", True)
        tag_editor_module.refresh_all_tag_appearance_chips()
        assert "#000000" in chip.styleSheet()
        assert "High-contrast safety substitute" in chip.toolTip()
        assert "Application state" not in chip.accessibleName()
    finally:
        app.setProperty("collectigenHighContrast", False)
        chips.close()
        tag_editor_module.reset_default_tag_appearance_service()


def test_appearance_preview_refresh_retires_children_without_windows(appearance_context):
    from PySide6.QtCore import QEvent
    from shiboken6 import getCppPointer,isValid
    from qt_app.tag_appearance_editor import TagAppearanceEditor
    app,categories,tags,general,explicit,module=appearance_context
    editor=TagAppearanceEditor(tags,categories,tag_id=general.id)
    editor.show(); app.processEvents()
    top_levels={getCppPointer(widget)[0] for widget in app.topLevelWidgets()}
    retired=[]
    try:
        for _ in range(12):
            old=editor.preview_chip; retired.append(old)
            owner=old.parentWidget(); editor._refresh_preview()
            assert old.parentWidget() is owner and not old.isWindow()
            assert old.isHidden() and not old.isEnabled()
            assert editor.preview_chip is not old
            assert {getCppPointer(widget)[0] for widget in app.topLevelWidgets()}<=top_levels
        app.sendPostedEvents(None,QEvent.DeferredDelete)
        assert all(not isValid(widget) for widget in retired)
    finally:
        editor.close(); editor.deleteLater(); app.processEvents()


@pytest.mark.parametrize("theme", ["light", "dark"])
def test_chip_defaults_do_not_feed_back_own_stylesheet(qt_test_scope, tmp_path, theme):
    from PySide6.QtGui import QPalette
    from PySide6.QtWidgets import QWidget, QHBoxLayout, QLineEdit
    from qt_app.theme import apply_theme
    from qt_app.tag_editor import TagChip, reset_default_tag_appearance_service
    app=qt_test_scope.app; apply_theme(app,theme,False)
    reset_default_tag_appearance_service(tmp_path/'appearance.json')
    owner=QWidget();layout=QHBoxLayout(owner)
    chip=TagChip('white footwear',category_label='Footwear',selectable=True,stable_id='synthetic')
    other=QLineEdit();layout.addWidget(chip);layout.addWidget(other)
    owner.resize(600,100);qt_test_scope.show(owner)
    expected=app.palette().color(QPalette.Base).name().upper()
    try:
        for action in (lambda:chip.set_selected(True),lambda:chip.setEnabled(False),
                       lambda:chip.setEnabled(True),chip.setFocus,other.setFocus):
            action();qt_test_scope.settle()
            assert chip._appearance_theme()['background']==expected
            assert 'background:'+expected in chip.styleSheet()
            assert chip._selected
    finally:reset_default_tag_appearance_service()
