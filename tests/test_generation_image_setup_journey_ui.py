"""Selected Dataset image to reviewed reusable setup and a separate Generate draft."""
from __future__ import annotations

import json
import os
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

from PySide6.QtCore import QPoint, Qt, QTimer
from PySide6.QtGui import QColor, QImage
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QAbstractButton, QCheckBox, QDialog, QDoubleSpinBox


@pytest.mark.parametrize("with_suggestion,recover_setup,adjust_strength,purpose_suggestions,custom_resources,saved_text_copy,from_ingest", [
    (False, False, False, False, False, False, False), (True, False, False, False, False, False, False),
    (True, True, False, False, False, False, False), (False, False, True, False, False, False, False),
    (True, False, False, True, False, False, False), (False, False, False, False, True, False, False),
    (False, False, False, False, False, True, False), (False, False, False, False, False, True, True),
])
def test_selected_image_to_reusable_setup_and_new_generate_draft(
        monkeypatch, tmp_path, qt_test_scope, with_suggestion, recover_setup, adjust_strength,
        purpose_suggestions, custom_resources, saved_text_copy, from_ingest):
    from core import ImageRecord
    from core.annotation import GenerationRecord, GenerationResource
    from core.generation_planning import load_plan
    from core.generation_recipes import load_recipe
    from core.model_resource_registry import ModelResourceRegistry
    from core.library_profiles import LibraryProfile, LibraryProfileRegistry, LibraryRole
    from core.settings import AppSettings
    from qt_app import generation_workflow
    from core.generation_execution import SwarmLocalAdapter
    from qt_app.generation_image_setup_dialog import ImageGenerationSetupDialog, _SavedTextPartDialog
    from core import generation_image_suggestions
    from qt_app.generation_recipe_dialog import GenerationRecipeDialog
    from qt_app.model_selector_dialog import ModelSelectorDialog
    from qt_app.generation_saved_work_dialog import SavedGenerationWorkDialog
    from qt_app.main_window import TagManagerWindow
    import qt_app.main_window as main_window
    if recover_setup:
        # This route tests return continuity, not the optional component inventory.
        from qt_app.pages import SetupPage
        monkeypatch.setattr(SetupPage, "_start_component_inventory", lambda self: None)

    monkeypatch.setenv("TAG_MANAGER_UI_TEST", "1")
    monkeypatch.setattr(main_window, "USER_DATA_DIR", tmp_path / "profile")
    monkeypatch.setattr(generation_workflow, "USER_DATA_DIR", tmp_path / "profile")
    monkeypatch.setattr(generation_workflow, "MODEL_RESOURCES_PATH", tmp_path / "models.json")
    monkeypatch.setattr(SwarmLocalAdapter, "probe", lambda *_args, **_kwargs:
                        (_ for _ in ()).throw(AssertionError("Preset review must not probe a generator")))
    suggestion_calls = []
    def fake_suggestion(path, _settings, *, selected_kinds, cancelled):
        suggestion_calls.append((Path(path), selected_kinds))
        assert not cancelled()
        if recover_setup and len(suggestion_calls) == 1:
            raise RuntimeError("synthetic local description model unavailable")
        kinds = selected_kinds if purpose_suggestions else ("other",)
        return SimpleNamespace(proposals=tuple(SimpleNamespace(
            kind=kind, text=f"Uncertain {kind} detail",
            source_label="Local AI suggestion (uncertain)", model_id="synthetic/captioner",
        ) for kind in kinds), notes=())
    monkeypatch.setattr(generation_image_suggestions, "suggest_image_setup_parts", fake_suggestion)
    custom_inspection = None
    if custom_resources:
        from tests.test_model_companion_readiness import model
        custom_inspection = model(tmp_path / "models" / "chosen-base.safetensors", payload=7)
        registry = ModelResourceRegistry(tmp_path / "models.json")
        registry.register(custom_inspection, role="checkpoint", family="SDXL",
                          expected_registry=registry.snapshot()[1])
    library = tmp_path / "Synthetic Dataset"; library.mkdir()
    source_dir = tmp_path / "Synthetic Ingest" if from_ingest else library
    source_dir.mkdir(exist_ok=True)
    image_path = source_dir / "favorite.png"
    image = QImage(320, 240, QImage.Format_RGB32); image.fill(QColor("#426d93"))
    assert image.save(str(image_path))
    checkpoint = GenerationResource(id="checkpoint", role="checkpoint", name="portrait.safetensors",
        hashes={"sha256": "a" * 64}, compatibility=["SDXL"])
    lora = GenerationResource(id="lora", role="lora", name="eyes.safetensors",
        hashes={"sha256": "b" * 64}, weights={"model": .7, "text_encoder": .4})
    outfit_lora = GenerationResource(id="outfit", role="lora", name="outfit.safetensors",
        hashes={"sha256": "c" * 64}, weights={"model": .6})
    source_resources = [checkpoint, lora, outfit_lora]
    if custom_resources:
        source_resources.append(GenerationResource(id="old-vae", role="vae",
            name="old-vae.safetensors", hashes={"sha256": "d" * 64}))
    record = ImageRecord(image_path)
    record.annotation.sdxl_tags = ["blue eyes"]
    record.annotation.plain_language = ["rainy street"]
    record.annotation.generation_records = [GenerationRecord(
        model="", model_hash="a" * 64, resources=source_resources, steps=24,
        width=832, height=1216, positive_prompt="do not silently reuse original prompt",
        raw="SYNTHETIC_RAW_NOT_A_PRESET")]
    record.save_sidecar()
    profile = LibraryProfile.create("Synthetic Dataset", library, LibraryRole.LOCAL_ONLY)
    settings = AppSettings()
    settings.set_library_registry(LibraryProfileRegistry([profile]), active_library_id=profile.stable_id)
    if from_ingest:
        settings.ingest_directory = str(source_dir)
    settings.library_scope_ids = [profile.stable_id]
    settings.restore_last_dataset = True
    settings.check_dependencies_on_startup = False
    settings.check_updates_on_startup = False
    settings.gallery_content_level = "explicit"
    settings.gallery_hidden_ratings = []
    settings.gallery_blur_unknown = False
    settings.save()
    app = qt_test_scope.app
    capture_root = os.environ.get("COLLECTIGEN_IMAGE_SETUP_CAPTURE_DIR")
    reports = []
    if capture_root:
        import qt_visual_test as visual
        from PySide6.QtGui import QFont, QFontDatabase
        from qt_app.theme import apply_theme
        from tools.test_evidence import claim_output_directory
        if os.name == "nt":
            font_root = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
            for name in ("segoeui.ttf", "segoeuib.ttf"):
                assert QFontDatabase.addApplicationFont(str(font_root / name)) >= 0
            app.setFont(QFont("Segoe UI", 10))
        apply_theme(app, os.environ.get("COLLECTIGEN_IMAGE_SETUP_THEME", "dark"), False)
        output = claim_output_directory(Path(capture_root)); visual.OUTPUT = output
    def capture(widget, name):
        if capture_root:
            width, height = ((1920, 1080) if widget is window else
                             (640, 390) if isinstance(widget, _SavedTextPartDialog) else
                             (1000, 850) if isinstance(widget, ImageGenerationSetupDialog)
                             else (1000, 650))
            reports.append(visual.capture(app, widget, name, width, height))
    def click(widget):
        assert widget is not None and widget.isVisible() and widget.isEnabled(), phase[0]
        if isinstance(widget, QCheckBox):
            QTest.mouseClick(widget, Qt.LeftButton, pos=QPoint(12, widget.height() // 2))
        else:
            QTest.mouseClick(widget, Qt.LeftButton)
    def choose_task(wizard, title):
        tabs = wizard.task_tabs
        index = next(index for index in range(tabs.count()) if tabs.tabText(index) == title)
        QTest.mouseClick(tabs.tabBar(), Qt.LeftButton,
                         pos=tabs.tabBar().tabRect(index).center())
        assert tabs.currentIndex() == index
    def later(next_phase, action):
        phase[0] = next_phase
        QTimer.singleShot(0, action)
    phase = ["start"]; errors = []; deadline = time.monotonic() + (150 if capture_root else 75)
    active = [False]
    recipe_path = [None]
    draft_path = [None]
    before_setup_sidecar = [None]
    window = qt_test_scope.show(TagManagerWindow(settings=settings, genuinely_new_profile=False),
                                size=(1920, 1080))
    navigation = window.navigation
    item = next(navigation.item(index) for index in range(navigation.count())
                if navigation.item(index).text() == ("Ingest" if from_ingest else "Dataset"))
    QTest.mouseClick(navigation.viewport(), Qt.LeftButton,
                     pos=navigation.visualItemRect(item).center())
    driver = qt_test_scope.own_timer(QTimer()); driver.setInterval(25)
    def drive():
        if active[0]: return
        active[0] = True
        try:
            assert time.monotonic() < deadline, phase[0]
            visible = [widget for widget in QApplication.topLevelWidgets() if widget.isVisible()]
            wizard = next((widget for widget in visible if isinstance(widget, ImageGenerationSetupDialog)), None)
            selector = next((widget for widget in visible if isinstance(widget, ModelSelectorDialog)), None)
            browser = next((widget for widget in visible if isinstance(widget, SavedGenerationWorkDialog)), None)
            review = next((widget for widget in visible if isinstance(widget, GenerationRecipeDialog)), None)
            page = getattr(window, "ingest_page" if from_ingest else "dataset_page", None)
            generation = getattr(window, "_generation_dialog", None)
            if phase[0] == "start" and page is not None and page.isVisible():
                if from_ingest:
                    scan_command = next(command for command in window.command_bar._commands
                                        if command.source is page.refresh_button)
                    scan_button = next(button for command, button in window.command_bar._buttons
                                       if command is scan_command)
                    later("scan", lambda: click(scan_button))
                else:
                    later("scan", lambda: click(next(button for button in window.findChildren(QAbstractButton)
                         if button.text() == "Refresh Libraries" and button.isVisible())))
            elif phase[0] == "scan":
                if from_ingest:
                    if (page._scan_task is not None or page._state_scan_task is not None
                            or image_path not in page.images): return
                else:
                    if window._scan_thread is not None: return
                    if image_path not in page.dataset.images: return
                    tabs = page.stage_tabs
                    index = next(index for index in range(tabs.count()) if tabs.tabData(index) == "partial")
                    QTest.mouseClick(tabs, Qt.LeftButton, pos=tabs.tabRect(index).center())
                phase[0] = "select"
            elif phase[0] == "select":
                card = page.cards.get(str(image_path))
                if from_ingest and card is None:
                    tabs = page.stage_tabs
                    matching = [index for index in range(tabs.count())
                                if tabs.tabText(index).endswith("(1)")]
                    assert len(matching) == 1, [tabs.tabText(index) for index in range(tabs.count())]
                    if tabs.currentIndex() != matching[0]:
                        QTest.mouseClick(tabs, Qt.LeftButton,
                                         pos=tabs.tabRect(matching[0]).center())
                        return
                if card is None or not card.preview.isVisible(): return
                later("selected", lambda: click(card.preview))
            elif phase[0] == "selected":
                if page.current_path != image_path: return
                if from_ingest and (page.current_record is None or not page.inspector_actions.isVisible()): return
                before_setup_sidecar[0] = image_path.with_suffix(".tags.json").read_bytes()
                capture(window, "01_selected_image")
                if from_ingest:
                    assert page.inspector_actions.isEnabled()
                    QTest.qWait(30)
                    later("menu", lambda: click(page.inspector_actions))
                else:
                    later("menu", lambda: click(page.inspector_actions))
            elif phase[0] == "menu":
                menu = page.inspector_actions.menu()
                if not menu.isVisible(): return
                action = next(action for action in menu.actions()
                              if action.text() == "Create Generation Setup from Image…")
                later("wizard", lambda: QTest.mouseClick(menu, Qt.LeftButton,
                     pos=menu.actionGeometry(action).center()))
            elif phase[0] == "wizard" and wizard is not None:
                if wizard._source_preview_task is not None: return
                assert wizard.source_preview.path == image_path
                assert not wizard.source_preview.viewer._source.isNull()
                assert wizard.record_choice.currentData() == 0
                assert [wizard.text_tree.topLevelItem(i).text(2) for i in range(2)] == ["Tag", "Description"]
                assert wizard.exact_toggle.isHidden()
                assert wizard.task_tabs.tabText(wizard.task_tabs.currentIndex()) == "Prompt Text"
                assert not suggestion_calls
                capture(wizard, "02_setup_start")
                click(wizard.name); QTest.keyClicks(wizard.name, "Blue eyes and rain")
                choose_task(wizard, "Models & Settings")
                wizard.models_scroll.ensureWidgetVisible(wizard.include_model, 0, 24)
                QTest.qWait(30)
                click(wizard.include_model)
                click(wizard.include_sampling)
                click(wizard.lora_toggle)
                assert wizard.lora_tree.isVisible() and wizard.lora_tree.topLevelItemCount() == 2
                excluded = wizard.lora_tree.topLevelItem(1)
                QTest.mouseClick(wizard.lora_tree.viewport(), Qt.LeftButton,
                                 pos=QPoint(10, wizard.lora_tree.visualItemRect(excluded).center().y()))
                assert excluded.checkState(0) == Qt.Unchecked
                if adjust_strength:
                    first = wizard.lora_tree.topLevelItem(0)
                    override = wizard.lora_tree.itemWidget(first, 3)
                    toggle = override.findChild(QCheckBox)
                    value = override.findChild(QDoubleSpinBox)
                    assert toggle is not None and value is not None
                    click(toggle)
                    click(value)
                    QTest.keyClick(value, Qt.Key_A, Qt.ControlModifier)
                    QTest.keyClicks(value, "0.85")
                    QTest.keyClick(value, Qt.Key_Return)
                    assert value.value() == .85
                choose_task(wizard, "Prompt Text")
                for index in (0, 1):
                    row = wizard.text_tree.topLevelItem(index)
                    rect = wizard.text_tree.visualItemRect(row)
                    QTest.mouseClick(wizard.text_tree.viewport(), Qt.LeftButton,
                                     pos=QPoint(10, rect.center().y()))
                    assert row.checkState(0) == Qt.Checked
                if saved_text_copy:
                    saved_row = wizard.text_tree.topLevelItem(1)
                    QTest.mouseClick(wizard.text_tree.viewport(), Qt.LeftButton,
                        pos=QPoint(180, wizard.text_tree.visualItemRect(saved_row).center().y()))
                    assert wizard.text_tree.currentItem() is saved_row
                    wizard.scroll.ensureWidgetVisible(wizard.edit_saved_text_button, 0, 24)
                    QTest.qWait(30)
                    def edit_saved_copy():
                        editor = QApplication.activeModalWidget()
                        assert isinstance(editor, _SavedTextPartDialog)
                        assert editor.edited_text.toPlainText() == "rainy street"
                        capture(editor, "03_edit_saved_description")
                        click(editor.edited_text)
                        QTest.keyClick(editor.edited_text, Qt.Key_A, Qt.ControlModifier)
                        QTest.keyClicks(editor.edited_text, "blue-eyed character")
                        assert editor.purpose.currentData() == "character"
                        click(editor.use_button)
                        phase[0] = "edited_saved_text"
                    QTimer.singleShot(100, edit_saved_copy)
                    later("editing_saved_text", lambda: click(wizard.edit_saved_text_button))
                elif with_suggestion:
                    later("suggest_open", lambda: choose_task(wizard, "Image Suggestions"))
                elif custom_resources:
                    later("customize", lambda: (
                        choose_task(wizard, "Models & Settings"), click(wizard.resource_toggle)))
                else:
                    later("review", lambda: click(wizard.review_button))
            elif phase[0] == "edited_saved_text" and wizard is not None:
                assert wizard.text_tree.topLevelItem(1).checkState(0) == Qt.Unchecked
                assert wizard.part_checks["character"].isChecked()
                assert wizard.part_fields["character"].text() == "blue-eyed character"
                capture(wizard, "03_edited_saved_text")
                later("review", lambda: click(wizard.review_button))
            elif phase[0] == "customize" and wizard is not None:
                assert wizard.resource_panel.isVisible()
                assert wizard.recorded_resource_tree.topLevelItemCount() == 2
                old_vae = wizard.recorded_resource_tree.topLevelItem(1)
                old_vae.setCheckState(0, Qt.Unchecked)
                capture(wizard, "03_customize_exact_components")
                later("model_picker", lambda: click(wizard.choose_checkpoint))
            elif phase[0] == "model_picker" and selector is not None:
                if selector._task is not None: return
                cards = selector.browser.cards
                if not cards.isVisible(): return
                row = next((cards.item(index) for index in range(cards.count())
                            if cards.item(index).data(Qt.UserRole).resource_id == custom_inspection.resource_id), None)
                if row is None: return
                cards.scrollToItem(row)
                QTest.mouseClick(cards.viewport(), Qt.LeftButton,
                                 pos=cards.visualItemRect(row).center())
                phase[0] = "model_picker_verify"
            elif phase[0] == "model_picker_verify" and selector is not None:
                if selector._task is not None or not selector.use_button.isEnabled(): return
                phase[0] = "custom_review"
                click(selector.use_button)
            elif phase[0] == "custom_review" and wizard is not None:
                if wizard.chosen_resource_tree.topLevelItemCount() != 1: return
                assert wizard.recorded_resource_tree.topLevelItem(0).checkState(0) == Qt.Unchecked
                assert wizard.recorded_resource_tree.topLevelItem(1).checkState(0) == Qt.Unchecked
                assert wizard.chosen_resource_tree.topLevelItemCount() == 1
                capture(wizard, "03_chosen_exact_model")
                later("review", lambda: click(wizard.review_button))
            elif phase[0] == "suggest_open" and wizard is not None:
                assert wizard.parts_panel.isVisible()
                if purpose_suggestions:
                    wizard.suggestions_scroll.ensureWidgetVisible(wizard.suggestion_goal)
                    click(wizard.suggestion_goal)
                    QTest.keyClick(wizard.suggestion_goal, Qt.Key_End)
                    QTest.keyClick(wizard.suggestion_goal, Qt.Key_Return)
                    assert wizard.suggestion_goal.currentData() == ("character", "scene", "pose", "style")
                later("suggest_running", lambda: click(wizard.suggest_button))
            elif phase[0] == "suggest_running" and wizard is not None:
                if recover_setup and len(suggestion_calls) == 1:
                    if not wizard.review_description_setup_button.isVisible(): return
                    assert wizard.name.text() == "Blue eyes and rain"
                    assert wizard.text_tree.topLevelItem(0).checkState(0) == Qt.Checked
                    capture(wizard, "03_suggestion_unavailable")
                    later("description_setup", lambda: click(wizard.review_description_setup_button))
                    return
                if not wizard.suggestion_choice.count(): return
                requested = (("character", "scene", "pose", "style") if purpose_suggestions else ("other",))
                assert suggestion_calls == [(image_path, requested)] * (2 if recover_setup else 1)
                assert not wizard.part_fields["other"].toPlainText()
                assert not wizard.part_checks["other"].isChecked()
                if purpose_suggestions:
                    if wizard.suggestion_choice.count() != 4: return
                    assert not any(check.isChecked() for check in wizard.part_checks.values())
                    wizard.suggestions_scroll.ensureWidgetVisible(wizard.suggestion_text)
                    QTest.qWait(30)
                    click(wizard.suggestion_text)
                    QTest.keyClick(wizard.suggestion_text, Qt.Key_A, Qt.ControlModifier)
                    QTest.keyClicks(wizard.suggestion_text, "blue-eyed character")
                    wizard.suggestions_scroll.ensureWidgetVisible(wizard.use_suggestion_button)
                    QTest.qWait(30)
                    click(wizard.use_suggestion_button)
                    assert wizard.part_checks["character"].isChecked()
                    wizard.suggestions_scroll.ensureWidgetVisible(wizard.suggestion_choice)
                    QTest.qWait(30)
                    click(wizard.suggestion_choice)
                    QTest.keyClick(wizard.suggestion_choice, Qt.Key_Down)
                    QTest.keyClick(wizard.suggestion_choice, Qt.Key_Return)
                    assert wizard.suggestion_choice.currentIndex() == 1
                    wizard.suggestions_scroll.ensureWidgetVisible(wizard.discard_suggestion_button)
                    QTest.qWait(30)
                    click(wizard.discard_suggestion_button)
                    assert wizard.suggestion_choice.count() == 3
                    wizard.suggestions_scroll.ensureWidgetVisible(wizard.suggestion_choice)
                    QTest.qWait(30)
                    click(wizard.suggestion_choice)
                    QTest.keyClick(wizard.suggestion_choice, Qt.Key_Down)
                    QTest.keyClick(wizard.suggestion_choice, Qt.Key_Return)
                    assert wizard.suggestion_choice.currentIndex() == 2
                    assert wizard.suggestion_target.currentData() == "style"
                    # Leave the style proposal unused; only the edited character part is saved.
                else:
                    wizard.suggestions_scroll.ensureWidgetVisible(wizard.suggestion_target)
                    QTest.qWait(30)
                    click(wizard.suggestion_target)
                    QTest.keyClick(wizard.suggestion_target, Qt.Key_Home)
                    QTest.keyClick(wizard.suggestion_target, Qt.Key_Down)
                    QTest.keyClick(wizard.suggestion_target, Qt.Key_Down)
                    QTest.keyClick(wizard.suggestion_target, Qt.Key_Return)
                    assert wizard.suggestion_target.currentData() == "pose"
                    wizard.suggestions_scroll.ensureWidgetVisible(wizard.suggestion_text)
                    QTest.qWait(30)
                    click(wizard.suggestion_text)
                    QTest.keyClick(wizard.suggestion_text, Qt.Key_A, Qt.ControlModifier)
                    QTest.keyClicks(wizard.suggestion_text, "standing beneath a rainy sky")
                    wizard.suggestions_scroll.ensureWidgetVisible(wizard.use_suggestion_button)
                    QTest.qWait(30)
                    click(wizard.use_suggestion_button)
                    assert wizard.part_checks["pose"].isChecked()
                assert wizard.suggestion_source_toggle.isVisible()
                assert not wizard.suggestion_source_detail.isVisible()
                capture(wizard, "03_suggestion_edit")
                wizard.suggestions_scroll.ensureWidgetVisible(wizard.suggestion_source_toggle)
                click(wizard.suggestion_source_toggle)
                QTest.qWait(30)
                assert "synthetic/captioner" in wizard.suggestion_source_detail.text()
                assert wizard.suggestion_source_detail.isVisible()
                capture(wizard, "03_suggestion_source")
                later("review", lambda: click(wizard.review_button))
            elif phase[0] == "description_setup":
                setup = getattr(window, "setup_page", None)
                if setup is None or not setup.isVisible(): return
                assert setup.image_setup_return_panel.isVisible()
                assert setup.description_tasks_nav.currentItem().text()=="Model & Device"
                assert callable(getattr(window, "_image_setup_return", None))
                assert generation is not None and not generation.isVisible()
                capture(window, "03_description_setup_return")
                later("returned_to_setup", lambda: click(setup.image_setup_return_panel.action_button))
            elif phase[0] == "returned_to_setup" and wizard is not None:
                assert not window.setup_page.image_setup_return_panel.isVisible()
                assert wizard.name.text() == "Blue eyes and rain"
                assert wizard.text_tree.topLevelItem(0).checkState(0) == Qt.Checked
                assert wizard.lora_tree.topLevelItem(1).checkState(0) == Qt.Unchecked
                assert "Returned from Setup" in wizard.suggestion_status.text()
                capture(wizard, "03_returned_choices")
                later("suggest_running", lambda: click(wizard.suggest_button))
            elif phase[0] == "review" and wizard is not None:
                assert wizard.save_button.isEnabled()
                if with_suggestion:
                    expected_part = ({"kind": "character", "text": "blue-eyed character"}
                                     if purpose_suggestions else
                                     {"kind": "pose", "text": "standing beneath a rainy sky"})
                    assert wizard.recipe["prompt_parts"] == [
                        {"kind": "other", "text": "blue eyes"},
                        {"kind": "other", "text": "rainy street"}, expected_part,
                    ]
                    assert "Uncertain style detail" not in str(wizard.recipe)
                elif saved_text_copy:
                    assert wizard.recipe["prompt_parts"] == [
                        {"kind": "other", "text": "blue eyes"},
                        {"kind": "character", "text": "blue-eyed character"},
                    ]
                    assert "rainy street" not in str(wizard.recipe)
                elif custom_resources:
                    assert wizard.recipe["prompt_parts"] == [
                        {"kind": "other", "text": "blue eyes"},
                        {"kind": "other", "text": "rainy street"},
                    ]
                    assert wizard.recipe["schema_version"] == 3
                    assert wizard.recipe["settings"]["model_hash"] == custom_inspection.resource_id.removeprefix("sha256:")
                    assert "vae" not in wizard.recipe["settings"]
                else:
                    assert wizard.recipe["prompts"]["positive_prompt"] == "blue eyes, rainy street"
                assert len(wizard.recipe["resources"]) == 2
                assert all(row["id"] != "outfit" for row in wizard.recipe["resources"])
                if custom_resources:
                    assert {row["id"] for row in wizard.recipe["resources"]} == {
                        "lora", custom_inspection.resource_id,
                    }
                if adjust_strength:
                    assert wizard.recipe["resources"][1]["weights"] == {"model": .85, "text_encoder": .4}
                    assert "0.7 → 0.85" in wizard.strength_review.text()
                assert wizard.exact_toggle.isVisible()
                capture(wizard, "03_reviewed_choices")
                click(wizard.exact_toggle)
                assert wizard.exact.isVisible()
                capture(wizard, "04_exact_settings")
                later("saved", lambda: click(wizard.save_button))
            elif phase[0] == "saved" and wizard is None and generation is not None:
                paths = list((generation.storage_root / "recipes").glob("*.json"))
                if len(paths) != 1 or generation._pending: return
                recipe_path[0] = paths[0]
                recipe = load_recipe(paths[0])
                if with_suggestion:
                    assert recipe["prompt_parts"][-1] == (
                        {"kind": "character", "text": "blue-eyed character"} if purpose_suggestions else
                        {"kind": "pose", "text": "standing beneath a rainy sky"})
                elif saved_text_copy:
                    assert recipe["prompt_parts"] == [
                        {"kind": "other", "text": "blue eyes"},
                        {"kind": "character", "text": "blue-eyed character"},
                    ]
                elif custom_resources:
                    assert recipe["schema_version"] == 3
                    assert recipe["settings"]["model_hash"] == custom_inspection.resource_id.removeprefix("sha256:")
                    assert "vae" not in recipe["settings"]
                else:
                    assert recipe["prompts"]["positive_prompt"] == "blue eyes, rainy street"
                kept_lora = next(row for row in recipe["resources"] if row["id"] == "lora")
                assert kept_lora["weights"] == {
                    "model": .85 if adjust_strength else .7, "text_encoder": .4}
                assert image_path.with_suffix(".tags.json").read_bytes() == before_setup_sidecar[0]
                capture(generation, "05_saved_setup")
                later("source_closed", lambda: click(generation.close_button))
            elif phase[0] == "source_closed" and window._generation_dialog is None:
                generate_item = next(navigation.item(index)
                    for index in range(navigation.count())
                    if navigation.item(index).text() == "Generate")
                later("generate_landing", lambda: QTest.mouseClick(
                    navigation.viewport(), Qt.LeftButton,
                    pos=navigation.visualItemRect(generate_item).center(),
                ))
            elif phase[0] == "generate_landing" and window.generation_page.isVisible():
                later("browser", lambda: click(window.generation_page.use_setup_button))
            elif phase[0] == "browser" and browser is not None:
                if browser._task is not None: return
                row = next((browser.tree.topLevelItem(index)
                            for index in range(browser.tree.topLevelItemCount())
                            if browser.tree.topLevelItem(index).text(0) == "Blue eyes and rain"), None)
                if row is None: return
                browser.tree.scrollToItem(row)
                QTest.mouseClick(browser.tree.viewport(), Qt.LeftButton,
                                 pos=browser.tree.visualItemRect(row).center())
                capture(browser, "06_saved_setup_choice")
                later("apply_review", lambda: click(browser.open_button))
            elif phase[0] == "apply_review" and review is not None:
                assert review.prompts.isEnabled() and not review.prompts.isChecked()
                click(review.prompts)
                capture(review, "07_apply_review")
                later("applied", lambda: click(review.apply_button))
            elif phase[0] == "applied" and generation is not None and not generation._pending:
                expected_prompt = ("blue eyes, blue-eyed character" if saved_text_copy else
                                    "blue eyes, rainy street, blue-eyed character" if purpose_suggestions else
                                   "blue eyes, rainy street, standing beneath a rainy sky" if with_suggestion else
                                   "blue eyes, rainy street")
                if generation.plan.request.positive_prompt != expected_prompt: return
                assert generation.plan.request.steps == 24
                assert generation.plan.request.model_hash == (
                    custom_inspection.resource_id.removeprefix("sha256:") if custom_resources else "a" * 64)
                assert len(generation.plan.request.resources) == 2
                assert "A main model is recorded in this draft" in generation.model_setup_status.text()
                assert generation.binding is None and generation.prepared is None
                capture(generation, "08_applied_new_draft")
                draft_path[0] = generation._draft_path
                later("done", lambda: click(generation.close_button))
        except Exception as exc:
            errors.append(f"{phase[0]}: {type(exc).__name__}: {exc}")
            driver.stop()
            for widget in QApplication.topLevelWidgets():
                if isinstance(widget, QDialog) and widget.isVisible(): widget.reject()
        finally:
            active[0] = False
    driver.timeout.connect(drive); driver.start()
    try:
        while phase[0] != "done" and not errors and time.monotonic() < deadline:
            QTest.qWait(20); time.sleep(.002)
        assert not errors, "\n".join(errors)
        final_page = getattr(window, "dataset_page", None)
        assert phase[0] == "done", (phase[0],
            len(final_page.dataset.images) if final_page and final_page.dataset else None,
            len(final_page.cards) if final_page else None,
            window._scan_thread is not None)
        while (window._generation_dialog is not None or not draft_path[0].is_file()) and time.monotonic() < deadline:
            QTest.qWait(20); time.sleep(.002)
        assert recipe_path[0].is_file() and draft_path[0].is_file()
        saved = load_plan(draft_path[0])
        assert saved.request.positive_prompt == (
            "blue eyes, blue-eyed character" if saved_text_copy else
            "blue eyes, rainy street, blue-eyed character" if purpose_suggestions else
            "blue eyes, rainy street, standing beneath a rainy sky" if with_suggestion else
            "blue eyes, rainy street")
        saved_lora = next(row for row in saved.request.resources if row.id == "lora")
        assert saved_lora.weights == {
            "model": .85 if adjust_strength else .7, "text_encoder": .4}
        if capture_root:
            assert len(reports) == (13 if recover_setup else
                                    10 if with_suggestion or custom_resources or saved_text_copy else 8)
            assert all(not report["issues"] for report in reports)
            (output / "report.json").write_text(json.dumps({"captures": reports}, indent=2), encoding="utf-8")
    finally:
        driver.stop()
