"""Synthetic 1080p review of generation alternatives and saved setup previews."""
import argparse
import json
import os
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def capture_prompt_presets(app, visual, output, jobs):
    from PySide6.QtCore import Qt
    from qt_app.generation_prompt_templates_dialog import GenerationPromptTemplatesDialog
    from qt_app.swarm_preset_import_dialog import SwarmPresetImportDialog
    from qt_app.theme import apply_theme
    from tests.test_swarm_preset_import_ui import preset_import_rig
    views = []
    def wait(predicate):
        app.processEvents(); deadline = time.monotonic() + 15
        while not predicate() and time.monotonic() < deadline:
            app.processEvents(); time.sleep(.005)
        app.processEvents()
        if not predicate(): raise RuntimeError("Synthetic prompt collection did not settle")
    for theme in ("dark", "light"):
        apply_theme(app, theme)
        rig = preset_import_rig(output / theme)
        rig.projection["presets"][0]["param_map"]["model"] = "Unresolved source model"
        current = {"positive_prompt": "blue sculpture", "negative_prompt": "grain", "seed": 11,
            "steps": 18, "width": 512, "height": 512}
        editor = GenerationPromptTemplatesDialog(current, jobs=jobs, collection=rig.collection,
            swarm_import_service=rig.service)
        editor.show()
        def capture(dialog, name):
            views.append(visual.capture(app, dialog, "presets_" + name + "_" + theme, 1480, 920))
        editor.open_collection(); browser = editor._child; wait(lambda: browser._task is None)
        capture(browser, "empty_collection")
        browser.create_button.click(); wait(lambda: editor._child is None)
        editor.preset_name.setText("My sculpture lighting"); editor.positive_prompt.setPlainText("soft sculpture lighting")
        editor.save_collection_button.click(); save = editor._child
        save.preview_button.click(); wait(lambda: editor._task is None)
        assert save.confirm_button.isEnabled(), save.status_label.text()
        capture(save, "native_save_review")
        save.confirm_button.click(); wait(lambda: editor._task is None)
        save.reject(); wait(lambda: editor._child is None)
        assert editor.result_payload() is None
        editor.import_from_swarm(); child = editor._child
        capture(child, "source_consent")
        child.consent.setChecked(True); child.read_button.click(); wait(lambda: child._task is None)
        item = child.rows.topLevelItem(0); item.setCheckState(0, Qt.Checked); child.rows.setCurrentItem(item)
        child.preview_button.click(); wait(lambda: child._task is None)
        assert child._review is not None, child.status.text()
        capture(child, "source_review")
        child.apply_button.click(); wait(lambda: child._task is None)
        assert child.has_changed, child.status.text()
        capture(child, "imported")
        child.reject(); wait(lambda: editor._child is not None and editor._child is not child and editor._child._task is None)
        browser = editor._child; capture(browser, "populated_collection")
        target = next(browser.tree.topLevelItem(index) for index in range(browser.tree.topLevelItemCount())
            if "Portrait" in browser.tree.topLevelItem(index).text(0))
        browser.tree.setCurrentItem(target); browser.open_button.click()
        wait(lambda: editor._child is None and editor._task is None)
        editor.positive_mode.setCurrentIndex(editor.positive_mode.findData("compose"))
        editor.negative_mode.setCurrentIndex(editor.negative_mode.findData("replace"))
        editor.setting_checks["steps"].setChecked(True)
        editor.preview_button.click(); assert not editor.apply_button.isEnabled()
        capture(editor, "unsupported_fields_held")
        editor.acknowledge_omissions.setChecked(True); editor.preview_button.click()
        assert editor.apply_button.isEnabled(), editor.status.text()
        capture(editor, "exact_composed_preview")
        editor.apply_button.click()
        assert editor.result_payload()["request"]["positive_prompt"] == "soft blue sculpture light"
        rig.projection["presets"][0]["param_map"]["steps"] = "30"
        child = SwarmPresetImportDialog(jobs, service=rig.service)
        child.show(); child.consent.setChecked(True); child.read_button.click(); wait(lambda: child._task is None)
        item = child.rows.topLevelItem(0); item.setCheckState(0, Qt.Checked)
        child.preview_button.click(); wait(lambda: child._task is None)
        capture(child, "changed_source_keep_local")
        action = child.rows.itemWidget(item, 3)
        action.setCurrentIndex(action.findData("update")); child.preview_button.click(); wait(lambda: child._task is None)
        capture(child, "changed_source_update_review")
        child.reject(); editor.reject()
    return views


def capture_preset_browser(app, visual, output, jobs):
    from core.generation_prompt_templates import PromptPreset
    from core.generation_saved_work import PromptPresetCollection
    from qt_app.generation_prompt_templates_dialog import GenerationPromptTemplatesDialog
    from qt_app.theme import apply_theme
    views = []
    presets = [PromptPreset(f"synthetic-{index:03}",
        ("Lighting/Studio/" if index % 2 else "Style/Materials/")
        + ("Soft blue ceramic sculpture with a long descriptive preset name " if index == 0 else "Synthetic preset ")
        + str(index), "A blue ceramic sculpture on a simple plinth, soft studio light, detailed surface texture",
        "grain, blur", {"steps": 20, "width": 1024, "height": 1024}) for index in range(105)]
    def wait(predicate):
        app.processEvents(); deadline = time.monotonic() + 15
        while not predicate() and time.monotonic() < deadline:
            app.processEvents(); time.sleep(.005)
        app.processEvents()
        if not predicate(): raise RuntimeError("Synthetic preset browser did not settle")
    for theme in ("dark", "light"):
        apply_theme(app, theme)
        collection = PromptPresetCollection(output / ("browser-" + theme))
        for preset in presets[:6]:
            collection.apply(collection.preview_save(preset), confirmed=True)
        editor = GenerationPromptTemplatesDialog({"positive_prompt": "Unchanged generation draft", "seed": 11},
            initial_context={"presets": [preset.to_dict() for preset in presets]}, jobs=jobs, collection=collection)
        editor.show(); editor.workflow_tabs.setCurrentIndex(0)
        browser = editor.preset_browser.browser
        def capture(dialog, name):
            views.append(visual.capture(app, dialog, "preset_browser_" + name + "_" + theme, 1480, 920))
        for mode in ("cards", "thumbnails", "list", "details"):
            browser.view_mode.setCurrentIndex(browser.view_mode.findData(mode))
            capture(editor, "draft_" + mode)
        editor.preset_browser.next_button.click()
        capture(editor, "draft_next_page")
        editor.preset_browser.search.setText("no synthetic match")
        capture(editor, "empty_search")
        editor.preset_browser.search.clear()
        browser.view_mode.setCurrentIndex(browser.view_mode.findData("cards"))
        browser.density.setCurrentIndex(0)
        group = next(item for item in browser._folder_items.values() if item.text(0).split(" (", 1)[0] == "Lighting")
        browser.folders.setCurrentItem(group)
        capture(editor, "logical_group_small_cards")
        browser.folders.setCurrentItem(browser.folders.topLevelItem(0))
        browser.density.setCurrentIndex(5)
        capture(editor, "large_cards")
        editor.preset_browser.select_resource(presets[0].preset_id)
        editor.open_preset_button.click()
        assert editor.preset_name.text() == presets[0].name
        editor.preview_button.click()
        capture(editor, "editor_preview")
        editor.open_collection(); saved = editor._child
        wait(lambda: saved._task is None)
        for mode in ("cards", "details"):
            control = saved.preset_browser.browser.view_mode
            control.setCurrentIndex(control.findData(mode))
            capture(saved, "collection_" + mode)
        saved.reject(); wait(lambda: editor._child is None)
        editor.reject(); app.processEvents()
    return views


def main():
    parser = argparse.ArgumentParser(); parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--prompt-presets-only", action="store_true", help="Capture synthetic durable prompt collection and reviewed import")
    parser.add_argument("--preset-browser-only", action="store_true", help="Capture shared preset views, paging and explicit editor opening")
    args = parser.parse_args()
    if args.prompt_presets_only and args.preset_browser_only:
        parser.error("Choose one focused preset scope.")
    from tools.test_evidence import claim_output_directory, build_test_evidence
    output = claim_output_directory(args.output)
    os.environ.update(QT_QPA_PLATFORM="offscreen", TAG_MANAGER_UI_TEST="1",
        TAG_MANAGER_UI_TEST_USER_DATA_DIR=str(output / "profile"), TAG_MANAGER_UI_TEST_CACHE_DIR=str(output / "cache"))
    import qt_visual_test as visual
    visual.OUTPUT = output
    from PySide6.QtGui import QFont, QFontDatabase
    from PySide6.QtWidgets import QApplication
    from core.background_jobs import BackgroundJobManager
    from core.generation_experiments import build_experiment
    from core.generation_recipes import make_recipe
    from qt_app.generation_dialog import GenerationDialog
    from qt_app.generation_experiment_dialog import GenerationExperimentDialog
    from qt_app.generation_recipe_dialog import GenerationRecipeDialog
    from qt_app.generation_finishing_dialog import GenerationFinishingDialog
    from qt_app.video_finishing_dialog import VideoFinishingDialog
    from qt_app.theme import APP_STYLESHEET, apply_theme
    from version import VERSION
    app = QApplication.instance() or QApplication([]); app.setStyle("Fusion"); app.setStyleSheet(APP_STYLESHEET)
    for name in ("segoeui.ttf", "segoeuib.ttf"):
        if QFontDatabase.addApplicationFont("C:/Windows/Fonts/" + name) < 0: raise RuntimeError("Segoe UI required")
    app.setFont(QFont("Segoe UI", 10)); jobs = BackgroundJobManager(); views = []
    if args.prompt_presets_only or args.preset_browser_only:
        try:
            views = (capture_preset_browser if args.preset_browser_only else capture_prompt_presets)(app, visual, output, jobs)
        finally:
            jobs.shutdown()
        report = dict(build_test_evidence(ROOT, VERSION, Path(__file__)),
            scope="prompt-preset-browser" if args.preset_browser_only else "prompt-preset-collection",
            views=views, status="passed" if not any(view["issues"] for view in views) else "needs_layout_review")
        (output / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        print(json.dumps({"status": report["status"], "views": len(views),
            "issues": {view["name"]: view["issues"] for view in views if view["issues"]}}))
        return 0 if report["status"] == "passed" else 1
    owner = GenerationDialog(jobs, storage_root=output / "generation")
    owner.plan = owner.plan.revise({"positive_prompt": "A synthetic blue sculpture", "seed": 42,
        "width": 512, "height": 512, "steps": 20, "cfg_scale": 7.0}, source="synthetic")
    owner._refresh_from_plan()
    def settle(predicate):
        deadline = time.monotonic() + 15
        while not predicate() and time.monotonic() < deadline:
            app.processEvents(); time.sleep(.005)
        if not predicate(): raise RuntimeError("Synthetic usability state did not settle")
    for theme in ("dark", "light"):
        apply_theme(app, theme); owner.show()
        owner.tabs.setCurrentIndex(3)
        views.append(visual.capture(app, owner, "results_empty_" + theme, 1760, 900))
        owner.tabs.setCurrentIndex(4)
        views.append(visual.capture(app, owner, "readiness_" + theme, 1760, 900))
    owner.hide()
    group = GenerationExperimentDialog(owner); owner._experiment_dialog = group
    for theme in ("dark", "light"):
        apply_theme(app, theme)
        group.show()
        group.axis.setCurrentIndex(0)
        group.experiment = None; group.refresh_tree()
        views.append(visual.capture(app, group, "alternatives_empty_" + theme, 1500, 900))
        group.experiment = build_experiment(owner.plan, axis="cfg_scale", values=[4.0, 8.0],
            column_axis="steps", column_values=[20, 30])
        group.axis.setCurrentIndex(group.axis.findData("cfg_scale")); group.values.setPlainText("4\n8")
        group.column_axis.setCurrentIndex(group.column_axis.findData("steps"))
        group.column_values.setPlainText("20\n30")
        group.status.setText("Four grid candidates share the same seed. Check pending candidates before generation.")
        group.refresh_tree()
        views.append(visual.capture(app, group, "comparison_grid_candidates_" + theme, 1500, 900))
        group.hide()
        changed = owner.plan.revise({"steps": 30, "cfg_scale": 5.0}, source="synthetic recipe")
        recipe = GenerationRecipeDialog(make_recipe("Synthetic illustration setup", changed), owner.plan,
            resource_notes=["Model unavailable: choose the exact resource in Models before generation."], parent=owner)
        recipe.show(); views.append(visual.capture(app, recipe, "recipe_preview_" + theme, 1050, 800)); recipe.close()
    from PIL import Image
    winner = output / "generation" / ("gen-" + "a" * 32) / "result.png"
    winner.parent.mkdir(parents=True)
    Image.new("RGB", (128, 128), "navy").save(winner)
    from PySide6.QtGui import QPixmap
    owner.receive_receipt({"state": "verified", "prepared": {"plan": owner.plan.to_dict()},
        "outputs": [{"path": str(winner)}]})
    # Presentation fixture only; actual receipt verification is covered by focused tests.
    owner.result_preview.set_image(QPixmap(str(winner)), winner)
    owner.result_preview.show()
    for theme in ("dark", "light"):
        apply_theme(app, theme); owner.show(); owner.tabs.setCurrentIndex(3)
        views.append(visual.capture(app, owner, "results_ready_" + theme, 1760, 900))
    owner.hide()
    from core.generation_experiments import save_experiment
    from core.generation_saved_work import save_named_recipe
    from qt_app.generation_saved_work_dialog import SavedGenerationWorkDialog
    saved = build_experiment(owner.plan, count=3, name="Sculpture lighting alternatives")
    saved_path = output / "generation" / "experiments" / (saved["id"] + ".json")
    saved_path.parent.mkdir(parents=True)
    save_experiment(saved_path, saved)
    save_named_recipe(output / "generation", make_recipe("Illustration at sunset", owner.plan))
    owner.save_to(owner._draft_path)
    for kind in ("groups", "recipes", "drafts"):
        browser = SavedGenerationWorkDialog(jobs, output / "generation", kind)
        settle(lambda: not browser.has_active_background_work())
        browser.tree.topLevelItem(0).setSelected(True)
        for theme in ("dark", "light"):
            apply_theme(app, theme); browser.show()
            views.append(visual.capture(app, browser, "saved_" + kind + "_" + theme, 1100, 650))
        browser.close()
    image_finish = GenerationFinishingDialog(jobs, output / "generation", [winner], lambda: [winner])
    image_finish.inspect_winner()
    deadline = time.monotonic() + 10
    while image_finish.has_active_background_work() and time.monotonic() < deadline:
        app.processEvents(); time.sleep(.005)
    if image_finish.has_active_background_work(): raise RuntimeError("Synthetic winner inspection timed out")
    image_finish.preview_finish()
    deadline = time.monotonic() + 10
    while image_finish.has_active_background_work() and time.monotonic() < deadline:
        app.processEvents(); time.sleep(.005)
    if image_finish._preview is None: raise RuntimeError(image_finish.status.text())
    image_finish.preview_original_image()
    settle(lambda: not image_finish.has_active_background_work())
    image_finish.create_version()
    settle(lambda: not image_finish.has_active_background_work())
    if not image_finish._finished: raise RuntimeError(image_finish.status.text())
    image_finish.load_saved_versions()
    settle(lambda: not image_finish.has_active_background_work())
    for theme in ("dark", "light"):
        apply_theme(app, theme); image_finish.show()
        views.append(visual.capture(app, image_finish, "image_finishing_" + theme, 1100, 850))
    image_finish.close()
    # Metadata-only synthetic video UI: no media file, decoder, or runtime launch.
    from core.video_generation import VideoSourceAsset
    sys.path.insert(0, str(ROOT / "tests"))
    from test_video_decoder import request
    from test_video_finishing_ui import _descriptor
    from core.video_generation import TemporalTiming, Rational
    timing = TemporalTiming(Rational(1, 24), 0, 4, Rational(24, 1),
                            duration_ticks=4, frame_pts=tuple(range(4)))
    asset = VideoSourceAsset("synthetic-video", "a" * 64, 100, "video:0", timing,
        {}, {"width": 64, "height": 64}, "local_only")
    reviewed = request()
    path = output / "synthetic-not-decoded.mp4"
    finish = VideoFinishingDialog(jobs, path, asset, reviewed, allowed_root=output,
        storage_root=output, verified_source=lambda: [_descriptor(path, asset, reviewed)])
    for theme in ("dark", "light"):
        apply_theme(app, theme); finish.show()
        views.append(visual.capture(app, finish, "video_finishing_" + theme, 1100, 700))
    finish.close()
    owner.close(); group.hide(); jobs.shutdown(); app.processEvents()
    report = dict(build_test_evidence(ROOT, VERSION, Path(__file__)), views=views,
        status="passed" if not any(v["issues"] for v in views) else "needs_layout_review")
    (output / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"status": report["status"], "views": len(views),
        "issues": {v["name"]: v["issues"] for v in views if v["issues"]}}))
    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
