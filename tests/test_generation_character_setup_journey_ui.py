"""Visible Tag Encyclopedia to reviewed Character setup and saved authority."""
from __future__ import annotations

import json
import os
import time
from pathlib import Path

import pytest
from PySide6.QtCore import QPoint, Qt, QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QDialog, QDialogButtonBox, QMessageBox, QStyle, QStyleOptionViewItem


@pytest.mark.parametrize("owner_kind,evidence_kind,use_now,use_focus,use_alternative", (
    ("character", "owner", False, False, False), ("outfit", "owner", False, False, False),
    ("character", "image_wide", False, False, False), ("outfit", "image_wide", False, False, False),
    ("character", "owner", True, False, False), ("character", "owner", True, True, False),
    ("outfit", "owner", True, False, False), ("outfit", "owner", True, True, False),
    ("character", "owner", True, True, True),
    ("outfit", "clothing_group", True, False, False),
    ("character", "starter", True, False, False),
    ("outfit", "starter", True, False, False),
    ("character", "starter_multi_look", True, True, True),
    ("character", "image_context", True, False, False),
    ("outfit", "image_context", True, False, False),
))
def test_tag_character_to_reviewed_saved_setup(monkeypatch, tmp_path, qt_test_scope,
                                                owner_kind, evidence_kind, use_now, use_focus,
                                                use_alternative):
    from core import TagDatabase
    from core.annotation import CharacterAnnotation, ImageAnnotation
    from core.app_state import AppState
    from core.character_database import CharacterDatabase
    from core.dataset_index import DatasetIndex
    from core.generation_execution import SwarmLocalAdapter
    from core.generation_planning import load_plan
    from core.generation_recipes import load_recipe, make_manual_recipe
    from core.generation_saved_work import save_named_recipe
    from core.settings import AppSettings
    from qt_app import generation_workflow, knowledge_page, main_window
    from qt_app.generation_character_setup_dialog import CharacterOutfitSetupDialog
    from qt_app.generation_recipe_dialog import GenerationRecipeDialog
    from qt_app.generation_saved_work_dialog import SavedGenerationWorkDialog

    monkeypatch.setenv("TAG_MANAGER_UI_TEST", "1")
    for module in (knowledge_page, main_window):
        for name, relative in (("USER_DATA_DIR", "user"),
                               ("CATEGORIES_PATH", "categories.json"),
                               ("PATTERNS_PATH", "patterns.json"),
                               ("RELATIONSHIPS_PATH", "relationships.json"),
                               ("CONSUMER_POLICIES_PATH", "consumer_policies.json")):
            if hasattr(module, name):
                monkeypatch.setattr(module, name, tmp_path / relative)
    fixture_defaults = tmp_path / "fixture-defaults"
    fixture_defaults.mkdir()
    # The synthetic Tag database has no bundled legacy composition Tags.
    # Keep the public category vocabulary but give the journey its own defaults.
    (fixture_defaults / "categories.json").write_bytes(
        (knowledge_page.DEFAULTS_DIR / "categories.json").read_bytes()
    )
    monkeypatch.setattr(knowledge_page, "DEFAULTS_DIR", fixture_defaults)
    user_root = tmp_path / "user"
    user_root.mkdir()
    if use_now:
        save_named_recipe(user_root / "generation", make_manual_recipe(
            "Unrelated saved setup", [{"kind": "character", "text": "red hair"}],
        ))
    monkeypatch.setattr(generation_workflow, "USER_DATA_DIR", user_root)
    monkeypatch.setattr(generation_workflow, "MODEL_RESOURCES_PATH", tmp_path / "models.json")
    import core.paths as paths
    monkeypatch.setattr(paths, "MODEL_RESOURCES_PATH", tmp_path / "models.json")
    monkeypatch.setattr(SwarmLocalAdapter, "probe", lambda *_args, **_kwargs:
                        (_ for _ in ()).throw(AssertionError("Setup apply must not probe a generator")))
    tags = TagDatabase(user_root / "tags.json")
    outfit_route = owner_kind == "outfit"
    group_route = evidence_kind == "clothing_group"
    context_route = evidence_kind == "image_context"
    multi_look_starter = evidence_kind == "starter_multi_look"
    starter_route = evidence_kind in {"starter", "starter_multi_look"}
    recurring_review = evidence_kind in {"owner", "clothing_group", "starter"} and use_now and not use_focus
    label = "Travel Coat" if outfit_route else "Selene"
    base_detail = "blue travel coat" if outfit_route else (
        "short hair" if use_alternative else "silver hair")
    detail = (("blue travel coat, red scarf" if outfit_route else "blue eyes, silver hair")
              if context_route else
              "short hair, freckles" if multi_look_starter else
              "blue travel coat, red scarf" if group_route else base_detail)
    preview_source = (context_route or (evidence_kind == "owner" and use_now
                      and not use_focus and not use_alternative))
    part_kind = ("outfit" if outfit_route else "character")
    setup_name = "Travel Coat outfit" if outfit_route else "Selene appearance"
    tag = tags.add_known_tag(label, category="character_outfit" if outfit_route else "character_identity")
    tags.save()
    characters = CharacterDatabase(user_root)
    if outfit_route:
        wearer = characters.add_character("Selene")
        owner = characters.add_outfit("Travel Coat", character_ids=[wearer.id],
                                      knowledge_tag={"tag_id": tag.id, "status": "reviewed"})
        clothing = ([base_detail, "red scarf"] if group_route else [base_detail])
        subject = CharacterAnnotation(slot=1, character_id=wearer.id,
                                      outfit_ids=[owner.id], tags={"clothing": clothing}
                                      if evidence_kind in {"owner", "clothing_group", "starter"} else {})
    else:
        owner = characters.add_character("Selene", knowledge_tag={
            "tag_id": tag.id, "status": "reviewed", "basis": "preferred_name",
        })
        subject = CharacterAnnotation(slot=1, character_id=owner.id,
                                      tags={"appearance": [base_detail] +
                                            (["green eyes"] if multi_look_starter else [])}
                                      if evidence_kind in {"owner", "starter", "starter_multi_look"} else {})
    path = tmp_path / "portrait.png"
    if preview_source:
        from PySide6.QtGui import QColor, QImage
        pixels = QImage(96, 72, QImage.Format_RGB32)
        pixels.fill(QColor("#547baa"))
        assert pixels.save(str(path))
    else:
        path.write_bytes(b"synthetic image")
    annotation = ImageAnnotation(
        image=path.name,
        characters=[subject], sdxl_tags=[label],
        global_tags={"appearance" if not outfit_route else "clothing":
                     ([base_detail, "red scarf" if outfit_route else "blue eyes"]
                      if context_route else [detail])}
        if evidence_kind in {"image_wide", "image_context"} else {},
        file_identity={"sha256": "a" * 64},
    )
    sidecar = path.with_suffix(".tags.json")
    sidecar.write_text(json.dumps(annotation.to_dict()), encoding="utf-8")
    source_bytes = sidecar.read_bytes()
    second_path = None
    second_sidecar = None
    second_source_bytes = None
    if recurring_review or context_route or use_alternative:
        second_path = tmp_path / "portrait-two.png"
        if preview_source:
            second_pixels = QImage(96, 72, QImage.Format_RGB32)
            second_pixels.fill(QColor("#739257"))
            assert second_pixels.save(str(second_path))
        else:
            second_path.write_bytes(b"synthetic second image")
        second_annotation = ImageAnnotation(
            image=second_path.name,
            characters=[subject] if context_route else [CharacterAnnotation(
                slot=1, character_id=wearer.id if outfit_route else owner.id,
                outfit_ids=[owner.id] if outfit_route else [],
                tags={"clothing" if outfit_route else "appearance": [
                    ("long hair" if use_alternative else base_detail),
                    "red scarf" if outfit_route else
                    ("blue eyes" if multi_look_starter else "green eyes"),
                ] + (["boots"] if group_route else [])},
            )],
            sdxl_tags=[label],
            global_tags={"appearance" if not outfit_route else "clothing":
                         [base_detail, "red scarf" if outfit_route else "blue eyes"]}
            if context_route else {},
            file_identity={"sha256": "b" * 64},
        )
        second_sidecar = second_path.with_suffix(".tags.json")
        second_sidecar.write_text(json.dumps(second_annotation.to_dict()), encoding="utf-8")
        second_source_bytes = second_sidecar.read_bytes()
    extra_sources = []
    if multi_look_starter:
        for source, marker in ((annotation, "c"), (second_annotation, "d")):
            extra_path = tmp_path / f"portrait-{marker}.png"
            extra_path.write_bytes(b"synthetic extra image")
            extra_payload = source.to_dict()
            extra_payload["image"] = extra_path.name
            extra_payload["file_identity"]["sha256"] = marker * 64
            extra_sidecar = extra_path.with_suffix(".tags.json")
            extra_sidecar.write_text(json.dumps(extra_payload), encoding="utf-8")
            extra_sources.append((extra_path, extra_sidecar, extra_sidecar.read_bytes()))
    settings = AppSettings()
    settings.restore_last_dataset = False
    settings.check_dependencies_on_startup = False
    settings.check_updates_on_startup = False
    state = AppState(settings=settings, knowledge=tags)
    window = qt_test_scope.show(main_window.TagManagerWindow(
        settings=settings, state=state, genuinely_new_profile=False,
    ))
    window.resize(1920, 1080)
    nav = next(window.navigation.item(index) for index in range(window.navigation.count())
               if window.navigation.item(index).text() == "Tag Encyclopedia")
    window.navigation.scrollToItem(nav)
    QTest.mouseClick(window.navigation.viewport(), Qt.LeftButton,
                     pos=window.navigation.visualItemRect(nav).center())
    deadline = time.monotonic() + 55
    while not hasattr(window, "knowledge_page") and time.monotonic() < deadline:
        qt_test_scope.settle(2)
    assert hasattr(window, "knowledge_page")
    page = window.knowledge_page
    while (not page.knowledge_search.isVisible() or not page.knowledge_search.isEnabled()
           ) and time.monotonic() < deadline:
        qt_test_scope.settle(2)
        time.sleep(.005)
    assert page.knowledge_search.isVisible() and page.knowledge_search.isEnabled()
    profile = settings.select_library_root(tmp_path, preferred_name="Portraits")
    dataset = state.dataset
    dataset.configure(settings.library_registry(),
                      preferred_library_id=profile.stable_id,
                      scope_library_ids=(profile.stable_id,))
    manager = dataset.manager(profile.stable_id)
    manager.root = tmp_path
    manager.images = [path] + ([second_path] if second_path is not None else []) + [
        source_path for source_path, _sidecar, _original in extra_sources
    ]
    manager.index = DatasetIndex(tmp_path, tmp_path / "dataset-cache")
    manager.index.put(path, [label])
    if second_path is not None:
        manager.index.put(second_path, [label])
    for source_path, _sidecar, _original in extra_sources:
        manager.index.put(source_path, [label])
    dataset.set_library_availability(profile.stable_id, "current")
    phase = ["open_tag"]
    errors = []
    captures = []
    preview_sidecar = [None]
    preview_bytes = [None]
    capture_dir = os.environ.get("COLLECTIGEN_CHARACTER_SETUP_CAPTURE_DIR")
    capture_theme = os.environ.get("COLLECTIGEN_CHARACTER_SETUP_THEME", "dark")
    if capture_dir:
        import qt_visual_test as visual
        from PySide6.QtGui import QFont, QFontDatabase
        from qt_app.theme import apply_theme
        from tools.test_evidence import claim_output_directory
        if os.name == "nt":
            font_root = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
            for name in ("segoeui.ttf", "segoeuib.ttf"):
                assert QFontDatabase.addApplicationFont(str(font_root / name)) >= 0
            qt_test_scope.app.setFont(QFont("Segoe UI", 10))
        assert capture_theme in {"dark", "light"}
        apply_theme(qt_test_scope.app, capture_theme, False)
        output = claim_output_directory(Path(capture_dir) /
                                        f"{owner_kind}-{evidence_kind}{'-use-now' if use_now else ''}{'-focused' if use_focus else ''}{'-alternatives' if use_alternative else ''}")
        visual.OUTPUT = output

    def capture(widget, name):
        if capture_dir:
            import qt_visual_test as visual
            report = visual.capture(qt_test_scope.app, widget, name,
                                    1920 if widget is window else 980,
                                    1080 if widget is window else 820)
            captures.append(report)

    def click(button):
        assert button.isVisible() and button.isEnabled(), f"{phase[0]}: {button.text()}"
        QTest.mouseClick(button, Qt.LeftButton)

    driver = qt_test_scope.own_timer(QTimer())
    driver.setInterval(25)

    def drive():
        try:
            assert time.monotonic() < deadline, phase[0]
            setup = next((widget for widget in QApplication.topLevelWidgets()
                          if isinstance(widget, CharacterOutfitSetupDialog)
                          and widget.isVisible()), None)
            tag_dialog = page._active_tag_editor_dialog
            if phase[0] == "open_tag" and tag_dialog is not None and tag_dialog.isVisible():
                assert page.current_tag_id == tag.id
                tab = page.tag_editor_tabs.tabBar()
                index = page.tag_identity_tab_index
                QTest.mouseClick(tab, Qt.LeftButton, pos=tab.tabRect(index).center())
                assert page.tag_identity_suggest_setup.isVisible()
                capture(tag_dialog, "01_character_record")
                phase[0] = "open_setup"
                QTimer.singleShot(0, lambda: click(page.tag_identity_suggest_setup))
            elif phase[0] == "open_setup" and setup is not None:
                assert (setup.owner_kind, setup.owner_id) == (owner_kind, owner.id)
                assert setup.library_tree.topLevelItem(0).checkState(0) == Qt.Checked
                assert not setup.preview.isVisible()
                capture(setup, "02_choose_scope")
                phase[0] = "find"
                click(setup.find_button)
            elif phase[0] in ("find", "focused") and setup is not None:
                if setup._review_task is not None:
                    return
                if not starter_route and not context_route and not setup.suggestion_tree.isVisible():
                    assert setup.individual_toggle.isVisible()
                    click(setup.individual_toggle)
                if not starter_route and not context_route:
                    assert setup.suggestion_tree.isVisible()
                if use_alternative and phase[0] == "find":
                    assert setup.alternative_summary.isVisible()
                    assert "short hair or long hair" in setup.alternative_summary.text()
                    assert not setup.starter_panel.isVisible()
                    if multi_look_starter:
                        capture(setup, "03_conflicting_looks_need_choice")
                else:
                    assert not setup.alternative_summary.isVisible(), setup.alternative_summary.text()
                assigned = (4 if multi_look_starter and phase[0] == "find" else
                            2 if recurring_review or context_route or (use_alternative and phase[0] == "find")
                            or (multi_look_starter and phase[0] == "focused") else 1)
                assert f"{assigned} with direct owner assignments" in setup.coverage_details.text()
                assert not setup.coverage_details.isVisible()
                if recurring_review:
                    click(setup.coverage_toggle)
                    assert setup.coverage_details.isVisible()
                    capture(setup, "03_source_coverage")
                    click(setup.coverage_toggle)
                if recurring_review and not group_route and not starter_route:
                    one_image_detail = "red scarf" if outfit_route else "green eyes"
                    one_image = next(setup.suggestion_tree.topLevelItem(index)
                                     for index in range(setup.suggestion_tree.topLevelItemCount())
                                     if setup.suggestion_tree.topLevelItem(index).text(1) == one_image_detail)
                    assert setup.show_one_image_details.isVisible()
                    assert one_image.isHidden()
                    capture(setup, "03a_recurring_first")
                    click(setup.show_one_image_details)
                    assert not one_image.isHidden()
                    capture(setup, "03b_optional_one_image")
                    click(setup.show_one_image_details)
                    assert one_image.isHidden()
                if phase[0] == "find" and use_focus:
                    click(setup.focus_toggle)
                    assert setup.focus_choice.isVisible()
                    setup.focus_choice.setFocus()
                    QTest.keyClick(setup.focus_choice, Qt.Key_Down)
                    assert setup.focus_choice.currentIndex() > 0
                    phase[0] = "focused"
                    return
                if use_focus:
                    assert "matching distinct images" in setup.focus_summary.text()
                if starter_route:
                    assert setup.starter_panel.isVisible()
                    starter_items = [setup.starter_tree.topLevelItem(index)
                                     for index in range(setup.starter_tree.topLevelItemCount())]
                    if multi_look_starter:
                        assert {item.text(1) for item in starter_items} == {
                            "short hair", "green eyes",
                        }
                        assert "2/2 eligible images" in setup.starter_summary.text()
                        next(item for item in starter_items
                             if item.text(1) == "green eyes").setCheckState(0, Qt.Unchecked)
                    else:
                        assert len(starter_items) == 1
                        assert starter_items[0].text(1) == detail
                    assert next(item for item in starter_items
                                if item.text(1) == base_detail).checkState(0) == Qt.Checked
                    capture(setup, "03_suggested_starter")
                    setup.image_scroll.ensureWidgetVisible(setup.use_starter_button)
                    qt_test_scope.app.processEvents()
                    phase[0] = "use"
                    click(setup.use_starter_button)
                    return
                if group_route:
                    assert setup.clothing_group_panel.isVisible()
                    assert "Shared details:" in setup.clothing_group_choice.itemText(1)
                    assert not setup.use_clothing_group_button.isEnabled()
                    capture(setup, "03_recurring_clothing_group")
                    setup.clothing_group_choice.setFocus()
                    QTest.keyClick(setup.clothing_group_choice, Qt.Key_Down)
                    assert setup.use_clothing_group_button.isEnabled()
                    phase[0] = "use"
                    click(setup.use_clothing_group_button)
                    return
                if context_route:
                    assert setup.context_panel.isVisible()
                    assert not setup.starter_panel.isVisible()
                    assert not setup.suggestion_tree.isVisible()
                    assert setup.individual_toggle.isVisible()
                    assert "may describe another person" in setup.context_summary.text()
                    wanted = {base_detail, "red scarf" if outfit_route else "blue eyes"}
                    ideas = [setup.context_tree.topLevelItem(index)
                             for index in range(setup.context_tree.topLevelItemCount())]
                    assert {item.text(1) for item in ideas} >= wanted
                    assert all(item.checkState(0) == Qt.Unchecked for item in ideas)
                    capture(setup, "03_recurring_image_ideas")
                    selected = next(item for item in ideas if item.text(1) == base_detail)
                    setup.context_tree.scrollToItem(selected)
                    row = setup.context_tree.visualRect(
                        setup.context_tree.indexFromItem(selected, 1))
                    QTest.mouseClick(setup.context_tree.viewport(), Qt.LeftButton,
                                     pos=row.center())
                    assert setup.context_review_button.isEnabled()
                    click(setup.context_review_button)
                    qt_test_scope.app.processEvents()
                    assert setup.context_evidence_panel.isVisible()
                    assert setup.context_source_choice.count() == 2
                    assert not setup.individual_panel.isVisible()
                    viewport = setup.image_scroll.viewport()
                    source_top = setup.context_view_source_button.mapTo(viewport, QPoint(0, 0)).y()
                    assert 0 <= source_top and (
                        source_top + setup.context_view_source_button.height() <= viewport.height()
                    )
                    capture(setup, "03_context_source_review")
                    phase[0] = "context_source_preview"
                    click(setup.context_view_source_button)
                    return
                item = next(setup.suggestion_tree.topLevelItem(index)
                            for index in range(setup.suggestion_tree.topLevelItemCount())
                            if setup.suggestion_tree.topLevelItem(index).text(1) == detail)
                expected_source = (
                    ("Assigned to this Outfit" if outfit_route else "Assigned to this Character")
                    if evidence_kind == "owner" else "Image-wide co-occurrence"
                )
                assert item.text(3) == expected_source
                setup.suggestion_tree.scrollToItem(item)
                setup.suggestion_tree.setCurrentItem(item)
                assert setup.destination_choice.isVisible() == (evidence_kind == "image_wide")
                index = setup.suggestion_tree.indexFromItem(item, 0)
                option = QStyleOptionViewItem()
                setup.suggestion_tree.itemDelegate().initStyleOption(option, index)
                option.rect = setup.suggestion_tree.visualRect(index)
                checkbox = setup.suggestion_tree.style().subElementRect(
                    QStyle.SE_ItemViewItemCheckIndicator, option, setup.suggestion_tree)
                assert checkbox.isValid() and not checkbox.isEmpty()
                QTest.mouseClick(setup.suggestion_tree.viewport(), Qt.LeftButton,
                                 pos=checkbox.center())
                assert item.checkState(0) == Qt.Checked
                if evidence_kind == "image_wide":
                    assert item.text(4) == "Other prompt text"
                    setup.destination_choice.setFocus()
                    QTest.keyClick(setup.destination_choice, Qt.Key_Home)
                    if outfit_route:
                        QTest.keyClick(setup.destination_choice, Qt.Key_Down)
                    assert item.text(4) == ("Outfit details" if outfit_route else
                                            "Character traits")
                capture(setup, "03_review_evidence")
                if preview_source:
                    click(setup.evidence_toggle)
                    assert setup.source_review_row.isVisible()
                    assert setup.source_choice.currentText().startswith("Portraits — portrait")
                    viewport = setup.image_scroll.viewport()
                    source_top = setup.view_source_button.mapTo(viewport, QPoint(0, 0)).y()
                    assert 0 <= source_top and (
                        source_top + setup.view_source_button.height() <= viewport.height()
                    )
                    capture(setup, "03_source_choices")
                    phase[0] = "source_preview"
                    click(setup.view_source_button)
                else:
                    phase[0] = "use"
                    click(setup.use_details_button)
            elif phase[0] == "source_preview" and setup is not None:
                preview = setup._source_preview_dialog
                if preview is None or not preview.isVisible():
                    return
                selected_path = Path(setup.source_choice.currentData().path)
                assert preview.protected_preview.path == selected_path
                preview_sidecar[0] = selected_path.with_suffix(".tags.json")
                preview_bytes[0] = preview_sidecar[0].read_bytes()
                assert setup.suggestion_tree.currentItem().checkState(0) == Qt.Checked
                capture(preview, "03_source_image")
                phase[0] = "source_return"
                QTimer.singleShot(0, lambda: click(preview.close_button))
            elif phase[0] == "source_return" and setup is not None:
                if setup._source_preview_dialog is not None:
                    return
                assert setup.suggestion_tree.currentItem().checkState(0) == Qt.Checked
                if owner_kind == "character":
                    preview_sidecar[0].write_bytes(preview_bytes[0] + b" ")
                    phase[0] = "source_changed"
                    click(setup.view_source_button)
                else:
                    phase[0] = "use"
                    click(setup.use_details_button)
            elif phase[0] == "context_source_preview" and setup is not None:
                preview = setup._source_preview_dialog
                if preview is None or not preview.isVisible():
                    return
                assert preview.protected_preview.path == Path(
                    setup.context_source_choice.currentData().path)
                assert "not confirmed" in preview.layout().itemAt(1).widget().text()
                capture(preview, "03_context_source_image")
                phase[0] = "context_source_return"
                QTimer.singleShot(0, lambda: click(preview.close_button))
            elif phase[0] == "context_source_return" and setup is not None:
                if setup._source_preview_dialog is not None:
                    return
                assert setup.context_evidence_panel.isVisible()
                assert all(setup.context_tree.topLevelItem(index).checkState(0) == Qt.Unchecked
                           for index in range(setup.context_tree.topLevelItemCount()))
                capture(setup, "03_context_return")
                phase[0] = "context_select"
            elif phase[0] == "context_select" and setup is not None:
                wanted = {base_detail, "red scarf" if outfit_route else "blue eyes"}
                ideas = [setup.context_tree.topLevelItem(index)
                         for index in range(setup.context_tree.topLevelItemCount())]
                for item in ideas:
                    if item.text(1) not in wanted:
                        continue
                    setup.context_tree.scrollToItem(item)
                    index = setup.context_tree.indexFromItem(item, 0)
                    option = QStyleOptionViewItem()
                    setup.context_tree.itemDelegate().initStyleOption(option, index)
                    option.rect = setup.context_tree.visualRect(index)
                    checkbox = setup.context_tree.style().subElementRect(
                        QStyle.SE_ItemViewItemCheckIndicator, option, setup.context_tree)
                    QTest.mouseClick(setup.context_tree.viewport(), Qt.LeftButton,
                                     pos=checkbox.center())
                    assert item.checkState(0) == Qt.Checked
                assert setup.use_context_button.isEnabled()
                assert setup.context_destination_choice.currentData() == "other"
                setup.context_destination_choice.setFocus()
                QTest.keyClick(setup.context_destination_choice, Qt.Key_Down)
                if outfit_route:
                    QTest.keyClick(setup.context_destination_choice, Qt.Key_Down)
                assert setup.context_destination_choice.currentData() == part_kind
                setup.image_scroll.ensureWidgetVisible(setup.use_context_button)
                capture(setup, "03a_selected_image_ideas")
                phase[0] = "use"
                click(setup.use_context_button)
            elif phase[0] == "source_changed" and setup is not None:
                assert setup._source_preview_dialog is None
                assert "Find Suggested Details again" in setup.source_error.text()
                assert setup.source_error.isVisible()
                capture(setup, "03_changed_source_hold")
                preview_sidecar[0].write_bytes(preview_bytes[0])
                manager.index.put(Path(setup.source_choice.currentData().path), [label])
                phase[0] = "refind"
                click(setup.find_button)
            elif phase[0] == "refind" and setup is not None:
                if setup._review_task is not None:
                    return
                if not setup.suggestion_tree.isVisible():
                    assert setup.individual_toggle.isVisible()
                    click(setup.individual_toggle)
                assert setup.suggestion_tree.isVisible()
                assert not setup.source_error.isVisible()
                item = next(setup.suggestion_tree.topLevelItem(index)
                            for index in range(setup.suggestion_tree.topLevelItemCount())
                            if setup.suggestion_tree.topLevelItem(index).text(1) == detail)
                setup.suggestion_tree.scrollToItem(item)
                setup.suggestion_tree.setCurrentItem(item)
                index = setup.suggestion_tree.indexFromItem(item, 0)
                option = QStyleOptionViewItem()
                setup.suggestion_tree.itemDelegate().initStyleOption(option, index)
                option.rect = setup.suggestion_tree.visualRect(index)
                checkbox = setup.suggestion_tree.style().subElementRect(
                    QStyle.SE_ItemViewItemCheckIndicator, option, setup.suggestion_tree)
                QTest.mouseClick(setup.suggestion_tree.viewport(), Qt.LeftButton,
                                 pos=checkbox.center())
                assert item.checkState(0) == Qt.Checked
                capture(setup, "03_refreshed_exact_source")
                phase[0] = "use"
                click(setup.use_details_button)
            elif phase[0] == "use" and setup is not None:
                if multi_look_starter:
                    assert setup.part_fields[part_kind].text() == "short hair"
                    setup.part_fields[part_kind].setText(detail)
                assert setup.part_fields[part_kind].text() == detail
                assert setup.task_tabs.currentWidget() is setup.edit_scroll
                scroll = setup.edit_scroll
                field_top = setup.part_fields[part_kind].mapTo(
                    scroll.viewport(), QPoint(0, 0)
                ).y()
                assert 0 <= field_top < scroll.viewport().height()
                capture(setup, "04_authored_part")
                phase[0] = "review"
                click(setup.review_button)
            elif phase[0] == "review" and setup is not None:
                assert setup.save_button.isEnabled()
                assert setup.preview.isVisible()
                capture(setup, "05_review_before_save")
                phase[0] = "save"
                click(setup.save_button)
            elif phase[0] == "save" and setup is None:
                choice = next((widget for widget in QApplication.topLevelWidgets()
                               if isinstance(widget, QMessageBox) and widget.isVisible()
                               and widget.windowTitle() == "Generation Setup saved"), None)
                if choice is None:
                    return
                saved = list((user_root / "generation" / "recipes").glob("*.json"))
                assert len(saved) == (2 if use_now else 1)
                selected = next(path for path in saved if load_recipe(path)["name"] == setup_name)
                assert load_recipe(selected)["prompt_parts"] == [
                    {"kind": part_kind, "text": detail},
                ]
                assert sidecar.read_bytes() == source_bytes
                if second_sidecar is not None:
                    assert second_sidecar.read_bytes() == second_source_bytes
                for _source_path, extra_sidecar, original in extra_sources:
                    assert extra_sidecar.read_bytes() == original
                if capture_dir:
                    assert choice.grab().save(str(output / "06_saved_choice.png"))
                action = next(button for button in choice.buttons()
                              if button.text() == ("Use in New Image" if use_now else "Keep for Later"))
                phase[0] = "use_now_open" if use_now else "saved_later"
                click(action)
            elif phase[0] == "saved_later" and tag_dialog is not None:
                assert getattr(window, "_generation_dialog", None) is None
                capture(window, "06_saved_return")
                phase[0] = "done"
                driver.stop()
                box = tag_dialog.findChild(QDialogButtonBox)
                click(box.button(QDialogButtonBox.Close))
            elif phase[0] == "use_now_open" and getattr(window, "_generation_dialog", None) is not None:
                assert page._active_tag_editor_dialog is None
                phase[0] = "done"
                driver.stop()
        except Exception as exc:
            errors.append(f"{phase[0]}: {type(exc).__name__}: {exc}")
            driver.stop()
            for widget in QApplication.topLevelWidgets():
                if isinstance(widget, QDialog) and widget.isVisible():
                    widget.reject()

    driver.timeout.connect(drive)
    try:
        page.knowledge_search.setFocus()
        QTest.keyClicks(page.knowledge_search, tag.display)
        driver.start()
        QTest.keyClick(page.knowledge_search, Qt.Key_Return)
        while phase[0] != "done" and not errors and time.monotonic() < deadline:
            QTest.qWait(20)
        driver.stop()
        assert not errors, "\n".join(errors)
        assert phase[0] == "done"
        if not use_now:
            assert not (user_root / "generation" / "drafts").exists()
            nav = next(window.navigation.item(index) for index in range(window.navigation.count())
                       if window.navigation.item(index).text() == "Generate")
            window.navigation.scrollToItem(nav)
            QTest.mouseClick(window.navigation.viewport(), Qt.LeftButton,
                             pos=window.navigation.visualItemRect(nav).center())
            while not hasattr(window, "generation_page") and time.monotonic() < deadline:
                qt_test_scope.settle(2)
            assert hasattr(window, "generation_page")
            assert getattr(window, "_generation_dialog", None) is None
        else:
            request = window._generation_dialog
            assert request is not None
            request.tabs.currentWidget().ensureWidgetVisible(request.load_recipe_button)
        phase[0] = "review_apply" if use_now else "browse_setup"

        def apply_drive():
            try:
                browser = next((widget for widget in QApplication.topLevelWidgets()
                                if isinstance(widget, SavedGenerationWorkDialog)
                                and widget.isVisible()), None)
                review = next((widget for widget in QApplication.topLevelWidgets()
                               if isinstance(widget, GenerationRecipeDialog)
                               and widget.isVisible()), None)
                if phase[0] == "browse_setup" and browser is not None:
                    if browser._task is not None:
                        return
                    assert browser.selection_only
                    assert getattr(window, "_generation_dialog", None) is None
                    row = next(browser.tree.topLevelItem(index)
                               for index in range(browser.tree.topLevelItemCount())
                               if browser.tree.topLevelItem(index).text(0) == setup_name)
                    browser.tree.scrollToItem(row)
                    QTest.mouseClick(browser.tree.viewport(), Qt.LeftButton,
                                     pos=browser.tree.visualItemRect(row).center())
                    capture(browser, "07_choose_saved_setup")
                    phase[0] = "review_apply"
                    QTest.mouseClick(browser.open_button, Qt.LeftButton)
                elif phase[0] == "review_apply" and review is not None:
                    QTest.mouseClick(review.prompts, Qt.LeftButton,
                                     pos=QPoint(12, review.prompts.height() // 2))
                    assert detail in review.preview.toPlainText()
                    capture(review, "08_review_application")
                    phase[0] = "applied"
                    QTest.mouseClick(review.apply_button, Qt.LeftButton)
            except Exception as exc:
                errors.append(f"{phase[0]}: {type(exc).__name__}: {exc}")
                driver.stop()
                for widget in QApplication.topLevelWidgets():
                    if isinstance(widget, QDialog) and widget.isVisible():
                        widget.reject()

        driver.timeout.disconnect(drive)
        driver.timeout.connect(apply_drive)
        driver.start()
        if not use_now:
            QTest.mouseClick(window.generation_page.use_setup_button, Qt.LeftButton)
        while phase[0] != "applied" and not errors and time.monotonic() < deadline:
            QTest.qWait(20)
        driver.stop()
        assert not errors, "\n".join(errors)
        assert phase[0] == "applied"
        request = window._generation_dialog
        assert request is not None
        assert request.plan.request.positive_prompt == detail
        assert request.plan.request.model_hash == ""
        assert request.binding is None and request.prepared is None
        capture(request, "09_applied_new_request")
        draft_path = request._draft_path
        QTest.mouseClick(request.close_button, Qt.LeftButton)
        while (getattr(window, "_generation_dialog", None) is not None
               or not draft_path.is_file()) and time.monotonic() < deadline:
            qt_test_scope.settle(2)
        assert getattr(window, "_generation_dialog", None) is None
        assert load_plan(draft_path).request.positive_prompt == detail
        assert not (user_root / "generation" / "jobs").exists()
        if capture_dir:
            assert all(not report["issues"] for report in captures), [
                (report["name"], report["issues"]) for report in captures if report["issues"]
            ]
            from tools.test_evidence import build_test_evidence
            from version import VERSION
            (output / "report.json").write_text(json.dumps({
                "route": f"Tag Encyclopedia > {owner_kind.title()} Knowledge > Suggest a Generation Setup",
                "theme": capture_theme, "captures": captures,
                "provenance": build_test_evidence(Path(__file__).resolve().parents[1],
                                                   VERSION, Path(__file__)),
            }, indent=2), encoding="utf-8")
    finally:
        driver.stop()
        for widget in QApplication.topLevelWidgets():
            if isinstance(widget, QDialog) and widget.isVisible():
                widget.reject()
