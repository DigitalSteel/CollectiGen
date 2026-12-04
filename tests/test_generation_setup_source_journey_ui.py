"""Generate's source choice reaches canonical saved work through visible controls."""
from __future__ import annotations

import json
import os
import time
from pathlib import Path

import pytest
from PySide6.QtCore import QPoint, Qt, QTimer
from PySide6.QtGui import QColor, QImage
from PySide6.QtTest import QTest
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QDialog, QDialogButtonBox, QMessageBox,
    QRadioButton, QStyle, QStyleOptionViewItem,
)


@pytest.mark.parametrize("source,theme", (
    ("character", "dark"), ("outfit", "dark"),
    ("manual", "dark"), ("cancel", "dark"),
    ("saved_character", "dark"), ("saved_character", "light"),
    ("saved_outfit", "dark"), ("saved_outfit", "light"),
    ("saved_character_stale", "dark"), ("saved_character_stale", "light"),
))
def test_generate_source_choice_to_saved_setup(monkeypatch, tmp_path, qt_test_scope, source, theme):
    from core import TagDatabase
    from core.annotation import CharacterAnnotation, ImageAnnotation
    from core.app_state import AppState
    from core.character_database import CharacterDatabase
    from core.dataset_index import DatasetIndex
    from core.generation_execution import SwarmLocalAdapter
    from core.generation_planning import load_plan
    from core.generation_recipes import load_recipe
    from core.settings import AppSettings
    from qt_app import generation_workflow, main_window
    from qt_app.generation_character_setup_dialog import CharacterOutfitSetupDialog
    from qt_app.generation_manual_setup_dialog import ManualGenerationSetupDialog
    from qt_app.generation_recipe_dialog import GenerationRecipeDialog
    from qt_app.generation_setup_source_dialog import GenerationSetupSourceDialog

    monkeypatch.setenv("TAG_MANAGER_UI_TEST", "1")
    profile = tmp_path / "profile"
    profile.mkdir()
    monkeypatch.setattr(main_window, "USER_DATA_DIR", profile)
    monkeypatch.setattr(main_window, "RELATIONSHIPS_PATH", profile / "relationships.json")
    monkeypatch.setattr(generation_workflow, "USER_DATA_DIR", profile)
    monkeypatch.setattr(generation_workflow, "MODEL_RESOURCES_PATH", tmp_path / "models.json")
    import core.paths as paths
    monkeypatch.setattr(paths, "MODEL_RESOURCES_PATH", tmp_path / "models.json")
    monkeypatch.setattr(SwarmLocalAdapter, "probe", lambda *_args, **_kwargs:
                        (_ for _ in ()).throw(AssertionError("Setup authoring must not probe a generator")))
    record_only = source.startswith("saved_")
    stale_saved_owner = source == "saved_character_stale"
    owner_kind = source.removeprefix("saved_").removesuffix("_stale")
    tags = TagDatabase(profile / "tags.json")
    character_tag = tags.add_known_tag("Selene", category="character_identity")
    outfit_tag = tags.add_known_tag("Travel Coat", category="character_outfit")
    tags.save()
    characters = CharacterDatabase(profile)
    character = characters.add_character("Selene", knowledge_tag={
        "tag_id": character_tag.id, "status": "reviewed", "basis": "preferred_name",
    }, sdxl_tags=["silver hair", "blue eyes"] if record_only else None,
        plain_language=["A traveler beside a lake"] if record_only else None)
    outfit = characters.add_outfit("Travel Coat", character_ids=[character.id],
                                  knowledge_tag={"tag_id": outfit_tag.id, "status": "reviewed"},
                                  sdxl_tags=["blue travel coat", "red scarf"] if record_only else None,
                                  plain_language=["Embroidered sleeves in winter"] if record_only else None)
    library = tmp_path / "portraits"
    library.mkdir()
    image_paths = []
    original_sources = {}
    for number, color in enumerate(("#547baa", "#739257"), 1):
        image_path = library / f"portrait-{number}.png"
        pixels = QImage(96, 72, QImage.Format_RGB32)
        pixels.fill(QColor(color))
        assert pixels.save(str(image_path))
        annotation = ImageAnnotation(
            image=image_path.name, sdxl_tags=["Selene", "Travel Coat"],
            characters=[CharacterAnnotation(
                slot=1, character_id=character.id, outfit_ids=[outfit.id],
                tags={"appearance": ["silver hair"], "clothing": ["blue travel coat"]},
            )], file_identity={"sha256": str(number) * 64},
        )
        sidecar = image_path.with_suffix(".tags.json")
        sidecar.write_text(json.dumps(annotation.to_dict()), encoding="utf-8")
        image_paths.append(image_path)
        original_sources[image_path] = image_path.read_bytes()
        original_sources[sidecar] = sidecar.read_bytes()
    for authority in (characters.characters_path, characters.outfits_path, tags.path):
        original_sources[authority] = authority.read_bytes()

    settings = AppSettings()
    settings.restore_last_dataset = False
    settings.check_dependencies_on_startup = False
    settings.check_updates_on_startup = False
    app_state = AppState(settings=settings, knowledge=tags)
    window = qt_test_scope.show(main_window.TagManagerWindow(
        settings=settings, state=app_state, genuinely_new_profile=False,
    ))
    window.resize(1920, 1080)
    if not record_only:
        library_profile = settings.select_library_root(library, preferred_name="Portraits")
        dataset = app_state.dataset
        dataset.configure(settings.library_registry(), preferred_library_id=library_profile.stable_id,
                          scope_library_ids=(library_profile.stable_id,))
        manager = dataset.manager(library_profile.stable_id)
        manager.root = library
        manager.images = image_paths
        manager.index = DatasetIndex(library, tmp_path / "dataset-cache")
        for image_path in image_paths:
            manager.index.put(image_path, ["Selene", "Travel Coat"])
        dataset.set_library_availability(library_profile.stable_id, "current")

    phase = ["source"]
    errors = []
    deadline = time.monotonic() + 60
    captures = []
    capture_root = os.environ.get("COLLECTIGEN_SETUP_SOURCE_CAPTURE_DIR")
    if capture_root:
        import qt_visual_test as visual
        from PySide6.QtGui import QFont, QFontDatabase
        from qt_app.theme import apply_theme
        from tools.test_evidence import claim_output_directory
        if os.name == "nt":
            font_root = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
            for name in ("segoeui.ttf", "segoeuib.ttf"):
                assert QFontDatabase.addApplicationFont(str(font_root / name)) >= 0
            qt_test_scope.app.setFont(QFont("Segoe UI", 10))
        apply_theme(qt_test_scope.app, theme, False)
        output = claim_output_directory(Path(capture_root) /
                                        (source if theme == "dark" else f"{source}-{theme}"))
        visual.OUTPUT = output

    def capture(widget, name):
        if capture_root:
            editor = isinstance(widget, (ManualGenerationSetupDialog, GenerationRecipeDialog))
            captures.append(visual.capture(qt_test_scope.app, widget, name,
                1920 if widget is window else 980 if editor else 620,
                1080 if widget is window else 820 if editor else 400))

    def click(widget):
        assert widget.isVisible() and widget.isEnabled(), f"{phase[0]}: {widget.text()}"
        position = (QPoint(12, widget.height() // 2)
                    if isinstance(widget, (QCheckBox, QRadioButton)) else widget.rect().center())
        QTest.mouseClick(widget, Qt.LeftButton, pos=position)

    def choose_task(composer, title):
        index = next(index for index in range(composer.task_tabs.count())
                     if composer.task_tabs.tabText(index) == title)
        assert composer.task_tabs.isTabVisible(index)
        bar = composer.task_tabs.tabBar()
        QTest.mouseClick(bar, Qt.LeftButton, pos=bar.tabRect(index).center())
        assert composer.task_tabs.currentIndex() == index

    def wait(predicate):
        while not predicate() and not errors and time.monotonic() < deadline:
            QTest.qWait(20)
        assert not errors, "\n".join(errors)
        assert predicate(), phase[0]

    nav = next(window.navigation.item(index) for index in range(window.navigation.count())
               if window.navigation.item(index).text() == "Generate")
    window.navigation.scrollToItem(nav)
    QTest.mouseClick(window.navigation.viewport(), Qt.LeftButton,
                     pos=window.navigation.visualItemRect(nav).center())
    wait(lambda: hasattr(window, "generation_page") and window.generation_page.isVisible())
    assert not hasattr(window, "knowledge_page"), "Generate must not require visiting Tag Encyclopedia"
    page = window.generation_page
    capture(window, "01_generate_entry")
    detail = "blue travel coat" if owner_kind == "outfit" else "silver hair"
    chosen_text = detail + ", user edit" if record_only else detail
    part_kind = "outfit" if owner_kind == "outfit" else "character"
    setup_name = "Travel Coat outfit" if owner_kind == "outfit" else "Selene appearance"
    if source == "manual":
        setup_name = "Manual portrait"
    driver = qt_test_scope.own_timer(QTimer())
    driver.setInterval(25)
    stale_changed = [False]

    def drive():
        try:
            assert time.monotonic() < deadline, phase[0]
            visible = [widget for widget in QApplication.topLevelWidgets() if widget.isVisible()]
            choice = next((widget for widget in visible if isinstance(widget, GenerationSetupSourceDialog)), None)
            composer = next((widget for widget in visible if isinstance(widget, ManualGenerationSetupDialog)), None)
            review = next((widget for widget in visible if isinstance(widget, GenerationRecipeDialog)), None)
            if phase[0] == "source" and choice is not None:
                assert choice.manual.isChecked() and not choice.identity.isVisible()
                capture(choice, "02_choose_source")
                if source == "cancel":
                    phase[0] = "done"
                    click(choice.buttons.button(QDialogButtonBox.Cancel))
                elif source == "manual":
                    phase[0] = "compose"
                    click(choice.buttons.button(QDialogButtonBox.Ok))
                else:
                    click(choice.outfit if owner_kind == "outfit" else choice.character)
                    assert choice.identity.isVisible()
                    assert not choice.buttons.button(QDialogButtonBox.Ok).isEnabled()
                    choice.identity.setFocus()
                    QTest.keyClick(choice.identity, Qt.Key_Down)
                    assert choice.selected_identity == (outfit.id if owner_kind == "outfit" else character.id)
                    capture(choice, "03_exact_identity")
                    phase[0] = "compose"
                    click(choice.buttons.button(QDialogButtonBox.Ok))
            elif phase[0] == "compose" and composer is not None:
                if source == "manual":
                    assert not isinstance(composer, CharacterOutfitSetupDialog)
                    composer.name.setFocus()
                    QTest.keyClick(composer.name, Qt.Key_A, Qt.ControlModifier)
                    QTest.keyClicks(composer.name, setup_name)
                    composer.part_fields[part_kind].setFocus()
                    QTest.keyClicks(composer.part_fields[part_kind], detail)
                    capture(composer, "04_manual_authoring")
                    phase[0] = "review"
                    click(composer.review_button)
                else:
                    assert isinstance(composer, CharacterOutfitSetupDialog)
                    assert (composer.owner_kind, composer.owner_id) == (
                        owner_kind, outfit.id if owner_kind == "outfit" else character.id)
                    if record_only:
                        assert composer.saved_group.isVisible()
                        assert composer.library_tree.topLevelItemCount() == 0
                        assert not composer.task_tabs.isTabVisible(1)
                        assert composer.saved_tree.topLevelItemCount() == 3
                        capture(composer, "04_saved_owner_details")
                        choose_task(composer, "Edit Setup")
                        click(composer.advanced_toggle)
                        assert composer.choose_checkpoint.isVisible()
                        capture(composer, "04_optional_exact_resources")
                        click(composer.advanced_toggle)
                        choose_task(composer, "Saved Details")
                        item = next(composer.saved_tree.topLevelItem(index)
                                    for index in range(composer.saved_tree.topLevelItemCount())
                                    if composer.saved_tree.topLevelItem(index).text(1) == detail)
                        composer.saved_tree.scrollToItem(item)
                        index = composer.saved_tree.indexFromItem(item, 0)
                        option = QStyleOptionViewItem()
                        composer.saved_tree.itemDelegate().initStyleOption(option, index)
                        option.rect = composer.saved_tree.visualRect(index)
                        checkbox = composer.saved_tree.style().subElementRect(
                            QStyle.SE_ItemViewItemCheckIndicator, option, composer.saved_tree)
                        QTest.mouseClick(composer.saved_tree.viewport(), Qt.LeftButton,
                                         pos=checkbox.center())
                        assert item.checkState(0) == Qt.Checked
                        capture(composer, "05_selected_saved_detail")
                        phase[0] = "author"
                        click(composer.use_saved_button)
                    else:
                        assert composer.library_tree.topLevelItem(0).checkState(0) == Qt.Checked
                        capture(composer, "04_checked_library_scope")
                        phase[0] = "find"
                        click(composer.find_button)
            elif phase[0] == "find" and composer is not None:
                if composer._review_task is not None:
                    return
                if not composer.suggestion_tree.isVisible():
                    assert composer.individual_toggle.isVisible()
                    click(composer.individual_toggle)
                item = next(composer.suggestion_tree.topLevelItem(index)
                            for index in range(composer.suggestion_tree.topLevelItemCount())
                            if composer.suggestion_tree.topLevelItem(index).text(1) == detail)
                assert item.checkState(0) == Qt.Unchecked
                assert item.text(2) == "2/2"
                assert item.text(3) == f"Assigned to this {source.title()}"
                composer.suggestion_tree.scrollToItem(item)
                index = composer.suggestion_tree.indexFromItem(item, 0)
                option = QStyleOptionViewItem()
                composer.suggestion_tree.itemDelegate().initStyleOption(option, index)
                option.rect = composer.suggestion_tree.visualRect(index)
                checkbox = composer.suggestion_tree.style().subElementRect(
                    QStyle.SE_ItemViewItemCheckIndicator, option, composer.suggestion_tree)
                assert checkbox.isValid() and not checkbox.isEmpty()
                QTest.mouseClick(composer.suggestion_tree.viewport(), Qt.LeftButton, pos=checkbox.center())
                assert item.checkState(0) == Qt.Checked
                capture(composer, "05_selected_recurring_evidence")
                phase[0] = "author"
                click(composer.use_details_button)
            elif phase[0] == "author" and composer is not None:
                assert composer.part_fields[part_kind].text() == detail
                assert composer.task_tabs.currentWidget() is composer.edit_scroll
                if record_only:
                    composer.part_fields[part_kind].setText(chosen_text)
                capture(composer, "06_authored_prompt_part")
                phase[0] = "review"
                click(composer.review_button)
            elif phase[0] == "review" and composer is not None:
                assert composer.preview.isVisible() and composer.save_button.isEnabled()
                capture(composer, "07_review_before_save")
                if stale_saved_owner and not stale_changed[0]:
                    current = CharacterDatabase(profile)
                    current.characters[character.id].plain_language.append(
                        "A newly reviewed owner description")
                    current.save()
                    for authority in (characters.characters_path, characters.outfits_path, tags.path):
                        original_sources[authority] = authority.read_bytes()
                    stale_changed[0] = True
                    phase[0] = "stale_hold"
                else:
                    phase[0] = "saved"
                click(composer.save_button)
            elif phase[0] == "stale_hold" and composer is not None:
                if composer._task is not None:
                    return
                assert composer.saved_path is None
                assert composer.refresh_saved_button.isVisible()
                assert composer.part_fields[part_kind].text() == chosen_text
                capture(composer, "07a_changed_owner_hold")
                phase[0] = "fresh_review"
                click(composer.refresh_saved_button)
            elif phase[0] == "fresh_review" and composer is not None:
                assert composer.saved_tree.topLevelItemCount() == 4
                assert composer.part_fields[part_kind].text() == chosen_text
                capture(composer, "07b_refreshed_owner_details")
                phase[0] = "save_after_refresh"
                click(composer.review_button)
            elif phase[0] == "save_after_refresh" and composer is not None:
                assert composer.preview.isVisible() and composer.save_button.isEnabled()
                phase[0] = "saved"
                click(composer.save_button)
            elif phase[0] == "saved" and composer is None:
                recipes = list((profile / "generation" / "recipes").glob("*.json"))
                assert len(recipes) == 1
                recipe = load_recipe(recipes[0])
                assert recipe["name"] == setup_name
                assert recipe["prompt_parts"] == [{"kind": part_kind, "text": chosen_text}]
                if source == "manual":
                    phase[0] = "done"
                    return
                saved_choice = next((widget for widget in visible if isinstance(widget, QMessageBox)
                                     and widget.windowTitle() == "Generation Setup saved"), None)
                if saved_choice is None:
                    return
                capture(saved_choice, "08_saved_next_action")
                action = "Use in New Image" if source == "character" or record_only else "Keep for Later"
                phase[0] = "apply" if action == "Use in New Image" else "done"
                click(next(button for button in saved_choice.buttons() if button.text() == action))
            elif phase[0] == "apply" and review is not None:
                assert not review.prompts.isChecked()
                click(review.prompts)
                assert chosen_text in review.preview.toPlainText()
                capture(review, "09_review_separate_draft_application")
                phase[0] = "applied"
                click(review.apply_button)
        except Exception as exc:
            errors.append(f"{phase[0]}: {type(exc).__name__}: {exc}")
            driver.stop()
            for widget in QApplication.topLevelWidgets():
                if isinstance(widget, QDialog) and widget.isVisible():
                    widget.reject()

    driver.timeout.connect(drive)
    try:
        driver.start()
        click(page.create_setup_button)
        wait(lambda: phase[0] in ("done", "applied"))
        driver.stop()
        if source == "character" or record_only:
            request = window._generation_dialog
            wait(lambda: not request._pending)
            assert request.plan.request.positive_prompt == chosen_text
            assert request.plan.request.model_hash == ""
            assert request.binding is None and request.prepared is None
            draft_path = request._draft_path
            click(request.close_button)
            wait(lambda: window._generation_dialog is None and draft_path.is_file())
            assert load_plan(draft_path).request.positive_prompt == chosen_text
        else:
            assert getattr(window, "_generation_dialog", None) is None
            assert not (profile / "generation" / "drafts").exists()
        if source == "cancel":
            assert not list((profile / "generation" / "recipes").glob("*.json"))
        assert not (profile / "generation" / "jobs").exists()
        assert page.isVisible() and page.create_setup_button.isEnabled()
        assert all(path.read_bytes() == original for path, original in original_sources.items())
        capture(window, "10_return_to_generate")
        if capture_root:
            assert all(not report["issues"] for report in captures), [
                (report["name"], report["issues"]) for report in captures if report["issues"]]
            from tools.test_evidence import build_test_evidence
            from version import VERSION
            (output / "report.json").write_text(json.dumps({
                "route": f"Generate > Create Generation Setup > {source}",
                "theme": theme, "captures": captures,
                "provenance": build_test_evidence(Path(__file__).resolve().parents[1],
                                                   VERSION, Path(__file__)),
            }, indent=2), encoding="utf-8")
    finally:
        driver.stop()
        for widget in QApplication.topLevelWidgets():
            if isinstance(widget, QDialog) and widget.isVisible():
                widget.reject()
        if capture_root and theme == "light":
            apply_theme(qt_test_scope.app, "dark", False)
