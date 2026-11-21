"""Generate's visible Video entry reopens one typed draft before making a workspace."""
from __future__ import annotations

import json
import os
import time
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

from PySide6.QtCore import Qt
from PySide6.QtGui import QTextCursor
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QFileDialog


def test_generate_video_recovery_keeps_submitted_job_after_draft_edit(
    monkeypatch, tmp_path, qt_test_scope,
):
    from core.settings import AppSettings
    from qt_app import main_window, video_generation_dialog, video_generation_workflow
    from qt_app.theme import apply_theme

    monkeypatch.setenv("TAG_MANAGER_UI_TEST", "1")
    for module in (main_window, video_generation_workflow):
        monkeypatch.setattr(module, "USER_DATA_DIR", tmp_path)
    import core.paths as paths
    for module in (paths, video_generation_workflow):
        monkeypatch.setattr(module, "MODEL_RESOURCES_PATH", tmp_path / "models.json")
    monkeypatch.setattr(video_generation_dialog, "verify_runtime", lambda _receipt: None)
    settings = AppSettings()
    settings.restore_last_dataset = False
    settings.check_dependencies_on_startup = False
    settings.check_updates_on_startup = False
    app = qt_test_scope.app
    theme = os.environ.get("COLLECTIGEN_VIDEO_JOB_RECOVERY_THEME", "dark")
    assert theme in {"dark", "light"}
    apply_theme(app, theme, False)
    capture_root = os.environ.get("COLLECTIGEN_VIDEO_JOB_RECOVERY_CAPTURE_DIR")
    captures = []
    if capture_root:
        import qt_visual_test as visual
        from PySide6.QtGui import QFont, QFontDatabase
        from tools.test_evidence import claim_output_directory
        if os.name == "nt":
            font_root = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
            for name in ("segoeui.ttf", "segoeuib.ttf"):
                assert QFontDatabase.addApplicationFont(str(font_root / name)) >= 0
            app.setFont(QFont("Segoe UI", 10))
        visual.OUTPUT = claim_output_directory(Path(capture_root) / theme)

    def capture(widget, name):
        if capture_root:
            import qt_visual_test as visual
            captures.append(visual.capture(app, widget, name, 1920, 1080))

    window = qt_test_scope.show(main_window.TagManagerWindow(
        settings=settings, genuinely_new_profile=False,
    ), size=(1920, 1080))
    nav = next(window.navigation.item(index) for index in range(window.navigation.count())
               if window.navigation.item(index).text() == "Generate")
    QTest.mouseClick(window.navigation.viewport(), Qt.LeftButton,
                     pos=window.navigation.visualItemRect(nav).center())
    page = window.generation_page
    page.media_choice.setCurrentIndex(page.media_choice.findData("video"))
    QTest.mouseClick(page.begin_button, Qt.LeftButton)
    draft = page.retained_workspace("video")
    assert draft is not None
    capture(draft, "01_new_video_request")

    def immediate(label, operation, completed, **_kwargs):
        try:
            completed(operation())
        except Exception as exc:
            draft._set_status(str(exc))
        draft._update_actions()

    draft._run = immediate
    submitted_adapter = object()
    draft._adapter = submitted_adapter
    draft._prepared = {"graph_plan": {"requires_review": False}}
    draft._runtime_receipt = object()
    job = SimpleNamespace(id="synthetic-retained-video-job", state="running",
                          result=None, error="", message="")
    draft.jobs.jobs[job.id] = job
    recovered = {"state": "verified", "job_id": job.id, "outputs": []}
    recovered_calls = []
    draft.service = SimpleNamespace(
        submit=lambda adapter, *_args, **_kwargs: job if adapter is submitted_adapter else None,
        recover=lambda job_id, adapter: (recovered_calls.append((job_id, adapter)) or recovered),
    )
    draft._update_actions()
    assert draft.submit_button.isVisible() and draft.submit_button.isEnabled()
    QTest.mouseClick(draft.submit_button, Qt.LeftButton)
    assert draft._job_id == job.id
    job.state = "failed"
    draft._job_terminal({"id": job.id, "result": {"state": "outcome_unknown"},
                         "error": ""})
    capture(draft, "02_uncertain_job_recovery")
    draft.positive.setFocus()
    QTest.keyClicks(draft.positive, "A different next-video idea")
    assert draft._prepared is None and draft._adapter is None
    assert "previously submitted video" in draft.status.text()
    assert draft.recover_button.isVisible() and draft.recover_button.isEnabled()
    capture(draft, "03_edited_draft_still_recovers_old_job")
    QTest.mouseClick(draft.more_actions_button, Qt.LeftButton)
    assert draft.recover_button.isVisible() and draft.recover_button.isEnabled()
    assert draft.submit_button.isVisible() and not draft.submit_button.isEnabled()
    QTest.mouseClick(draft.more_actions_button, Qt.LeftButton)
    QTest.mouseClick(draft.recover_button, Qt.LeftButton)
    assert recovered_calls == [(job.id, submitted_adapter)]
    assert draft._verified_receipt is recovered
    assert draft.preview_video_button.isVisible()
    assert not draft.recover_button.isEnabled()
    assert "different next-video idea" in draft.positive.toPlainText()
    assert draft._prepared is None and draft._adapter is None
    assert "Recovered exact video job state: verified" in draft.status.text()
    capture(draft, "04_verified_old_job_new_draft_unchanged")
    from core.video_generation_draft import load_video_draft
    saved_path = tmp_path / "edited-next-video.json"
    monkeypatch.setattr(QFileDialog, "getSaveFileName",
                        lambda *_args, **_kwargs: (str(saved_path), ""))
    assert draft.save_button.isVisible() and draft.save_button.isEnabled()
    QTest.mouseClick(draft.save_button, Qt.LeftButton)
    assert "different next-video idea" in load_video_draft(saved_path).controls["positive"]
    if capture_root:
        assert all(not report["issues"] for report in captures)
        from tools.test_evidence import build_test_evidence
        from version import VERSION
        output = Path(capture_root) / theme
        (output / "report.json").write_text(json.dumps({
            "route": "Generate > Video > Submit > Edit Draft > Recover Exact Job > Save Draft",
            "theme": theme, "captures": captures,
            "provenance": build_test_evidence(Path(__file__).resolve().parents[1],
                                               VERSION, Path(__file__)),
        }, indent=2), encoding="utf-8")
    draft._job_timer.stop()
    # The submitted runtime and job are synthetic test ownership, not a live process.
    draft._runtime_receipt = None
    draft._job_id = ""
    draft._submitted_job = None
    draft._job_adapter = None
    assert window.close()


def test_generate_video_open_draft_cancel_failure_and_saved_return(
    monkeypatch, tmp_path, qt_test_scope,
):
    from core.settings import AppSettings
    from core.video_generation import Rational, VideoGenerationRequest
    from core.video_generation_draft import load_video_draft, save_video_draft
    from qt_app import main_window, video_generation_workflow

    monkeypatch.setenv("TAG_MANAGER_UI_TEST", "1")
    monkeypatch.setattr(main_window, "USER_DATA_DIR", tmp_path)
    monkeypatch.setattr(video_generation_workflow, "USER_DATA_DIR", tmp_path)
    monkeypatch.setattr(video_generation_workflow, "MODEL_RESOURCES_PATH", tmp_path / "models.json")
    import core.paths as paths
    monkeypatch.setattr(paths, "MODEL_RESOURCES_PATH", tmp_path / "models.json")

    root = tmp_path / "video_generation"
    root.mkdir()
    source = root / "saved-clip.json"
    edited = root / "edited-clip.json"
    future = root / "future-clip.json"
    bad = root / "corrupt.json"
    bad.write_text("{ incomplete synthetic draft", encoding="utf-8")
    original = VideoGenerationRequest(
        task="t2v", model_resource_id="sha256:" + "a" * 64,
        positive_prompt="silver traveler crossing a quiet forest",
        negative_prompt="blur", goal="short silent clip", motion="slow walking",
        camera="gentle pan", width=512, height=288, frame_count=17,
        fps=Rational(12, 1), seed=417,
        resources=("sha256:" + "b" * 64, "sha256:" + "c" * 64),
    )
    save_video_draft(source, original)
    save_video_draft(future, replace(original, extra_fields={"future_extension": {"keep": True}}))
    original_bytes = source.read_bytes()
    picks = ["", str(bad), str(source), str(edited), str(future)]
    monkeypatch.setattr(QFileDialog, "getOpenFileName",
                        lambda *_args, **_kwargs: (picks.pop(0), ""))
    monkeypatch.setattr(QFileDialog, "getSaveFileName",
                        lambda *_args, **_kwargs: (str(edited), ""))

    settings = AppSettings()
    settings.restore_last_dataset = False
    settings.check_dependencies_on_startup = False
    settings.check_updates_on_startup = False
    app = QApplication.instance()
    capture_root = os.environ.get("COLLECTIGEN_VIDEO_DRAFT_ENTRY_CAPTURE_DIR")
    captures = []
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
        theme = os.environ.get("COLLECTIGEN_VIDEO_DRAFT_ENTRY_THEME", "dark")
        assert theme in {"dark", "light"}
        apply_theme(app, theme, False)
        output = claim_output_directory(Path(capture_root))
        visual.OUTPUT = output

    def capture(widget, name):
        if capture_root:
            captures.append(visual.capture(app, widget, name, 1920, 1080))

    def wait(predicate, seconds=20):
        deadline = time.monotonic() + seconds
        while not predicate() and time.monotonic() < deadline:
            QTest.qWait(20)
        assert predicate()

    window = qt_test_scope.show(main_window.TagManagerWindow(
        settings=settings, genuinely_new_profile=False,
    ))
    window.resize(1920, 1080)
    nav = next(window.navigation.item(index)
               for index in range(window.navigation.count())
               if window.navigation.item(index).text() == "Generate")
    window.navigation.scrollToItem(nav)
    QTest.mouseClick(window.navigation.viewport(), Qt.LeftButton,
                     pos=window.navigation.visualItemRect(nav).center())
    wait(lambda: hasattr(window, "generation_page") and window.generation_page.isVisible())
    page = window.generation_page
    page.media_choice.setCurrentIndex(page.media_choice.findData("video"))
    assert page.open_video_draft_button.isVisible()
    assert page.resume_button.isHidden()
    capture(window, "01_video_goal_and_open_choice")

    QTest.mouseClick(page.begin_button, Qt.LeftButton)
    wait(lambda: page.retained_workspace("video") is not None)
    first = page.retained_workspace("video")
    count = len(page._dialogs)
    assert first.section_bar.tabText(0) == "Request and Output"
    assert first.section_bar.currentIndex() == 0 and first.positive.isVisible()
    assert first.positive.hasFocus()
    QTest.mouseClick(first.section_bar, Qt.LeftButton,
                     pos=first.section_bar.tabRect(1).center())
    assert first.model_buttons["transformer"].isVisible()
    assert not first.source_root.isVisible()
    capture(window, "01a_named_model_task")
    QTest.mouseClick(first.section_bar, Qt.LeftButton,
                     pos=first.section_bar.tabRect(0).center())
    assert first.positive.isVisible() and not first.model_buttons["transformer"].isVisible()
    assert not first.runtime_settings_button.isChecked()
    assert "not verified" in first.runtime_summary.text()
    QTest.mouseClick(first.setup_jump_button, Qt.LeftButton)
    app.processEvents()
    assert first.section_bar.currentIndex() == 2
    assert first.runtime_settings_button.isChecked()
    assert first.source_root.hasFocus()
    capture(window, "01a_visible_local_setup_entry")
    for edit, value in (
        (first.source_root, str(tmp_path / "synthetic-comfy")),
        (first.python_executable, str(tmp_path / "synthetic-python" / "python.exe")),
        (first.python_runtime_root, str(tmp_path / "synthetic-python")),
    ):
        first.scroll.ensureWidgetVisible(edit)
        QTest.mouseClick(edit, Qt.LeftButton)
        QTest.keyClicks(edit, value)
    first.scroll.ensureWidgetVisible(first.suggest_workspace_button)
    app.processEvents()
    QTest.mouseClick(first.suggest_workspace_button, Qt.LeftButton)
    setup_values = first._setup_snapshot()
    assert "4 of 4 paths" in first.runtime_summary.text()
    assert "not verified" in first.runtime_summary.text()
    first.scroll.ensureWidgetVisible(first.save_setup_button)
    QTest.mouseClick(first.save_setup_button, Qt.LeftButton)
    wait(lambda: (first.storage_root / "local-video-runtime.json").is_file()
         and first._task is None and not first._setup_dirty())
    assert first._setup_snapshot() == setup_values
    first.runtime_settings_button.click()
    assert not first.runtime_settings_button.isChecked()
    capture(window, "01b_saved_local_setup_unverified")
    QTest.mouseClick(page.open_video_draft_button, Qt.LeftButton)
    assert len(page._dialogs) == count and page.retained_workspace("video") is first

    QTest.mouseClick(page.open_video_draft_button, Qt.LeftButton)
    assert len(page._dialogs) == count and page.retained_workspace("video") is first
    footer = window.statusBar().footer
    assert "Video draft needs attention" in footer.details.toPlainText()
    footer.details_button.click()
    capture(window, "02_invalid_file_keeps_existing_video")
    footer.details_button.click()

    QTest.mouseClick(page.open_video_draft_button, Qt.LeftButton)
    wait(lambda: len(page._dialogs) == count + 1)
    reopened = page.retained_workspace("video")
    assert reopened is not first and first in page._dialogs
    assert reopened.positive.toPlainText() == original.positive_prompt
    assert reopened.task_choice.currentData() == "t2v"
    assert reopened.positive.hasFocus()
    assert reopened.seed.text() == "417"
    assert reopened.frames.value() == 17 and reopened.fps.value() == 12
    assert reopened._models == {
        "transformer": original.model_resource_id,
        "text_encoder": original.resources[0], "vae": original.resources[1],
    }
    assert reopened._loaded_future is None
    assert reopened._setup_snapshot() == setup_values
    assert "4 of 4 paths" in reopened.runtime_summary.text()
    assert "not verified" in reopened.runtime_summary.text()
    assert page.draft_choice.currentText() == source.name
    assert "Video draft needs attention" not in footer.details.toPlainText()
    capture(window, "03_exact_saved_video_request")

    reopened.scroll.ensureWidgetVisible(reopened.seed)
    capture(window, "04_temporal_and_model_customization")
    reopened.positive.setFocus()
    reopened.positive.moveCursor(QTextCursor.End)
    QTest.keyClicks(reopened.positive, " beneath moonlight")
    assert reopened.save_button.isVisible()
    QTest.mouseClick(reopened.save_button, Qt.LeftButton)
    wait(edited.is_file)
    assert source.read_bytes() == original_bytes
    assert load_video_draft(edited).positive_prompt.endswith("beneath moonlight")

    QTest.mouseClick(page.open_video_draft_button, Qt.LeftButton)
    wait(lambda: len(page._dialogs) == count + 2)
    result = page.retained_workspace("video")
    assert result is not reopened and result is not first
    assert result.positive.toPlainText().endswith("beneath moonlight")
    assert result.seed.text() == "417"
    assert result.frames.value() == 17 and result.fps.value() == 12
    assert source.read_bytes() == original_bytes
    assert not (root / "jobs").exists()
    capture(window, "05_reopened_edited_video_draft")

    QTest.mouseClick(page.open_video_draft_button, Qt.LeftButton)
    wait(lambda: len(page._dialogs) == count + 3)
    held = page.retained_workspace("video")
    assert held._loaded_future is not None
    assert held.loaded_draft_note.isVisible()
    assert "inspect and save" in held.loaded_draft_note.text()
    assert held._loaded_request.extra_fields == {"future_extension": {"keep": True}}
    capture(window, "06_future_fields_held_for_inspection")
    assert picks == []

    # A new user can keep a prompt before any exact models have been chosen.
    incomplete = root / "unfinished-idea.json"
    monkeypatch.setattr(QFileDialog, "getSaveFileName",
                        lambda *_args, **_kwargs: (str(incomplete), ""))
    monkeypatch.setattr(QFileDialog, "getOpenFileName",
                        lambda *_args, **_kwargs: (str(incomplete), ""))
    QTest.mouseClick(page.begin_button, Qt.LeftButton)
    wait(lambda: len(page._dialogs) == count + 4)
    idea = page.retained_workspace("video")
    assert idea._models == {"transformer": "", "text_encoder": "", "vae": ""}
    idea.positive.setPlainText("a lantern floating through a synthetic city")
    assert idea.save_button.isVisible()
    capture(window, "07_ready_to_save_unfinished_idea")
    QTest.mouseClick(idea.save_button, Qt.LeftButton)
    wait(lambda: incomplete.is_file() and idea._task is None)
    from core.video_generation_draft import VideoAuthoringDraft
    assert isinstance(load_video_draft(incomplete), VideoAuthoringDraft)
    capture(window, "08_saved_unfinished_idea")
    QTest.mouseClick(page.open_video_draft_button, Qt.LeftButton)
    wait(lambda: len(page._dialogs) == count + 5)
    resumed = page.retained_workspace("video")
    assert resumed.positive.toPlainText() == idea.positive.toPlainText()
    assert resumed._models == idea._models
    assert resumed._loaded_authoring is not None
    assert "Complete the missing source or model choices" in resumed.status.text()
    assert not (root / "jobs").exists()
    capture(window, "09_reopened_unfinished_idea")
    if capture_root:
        assert all(not report["issues"] for report in captures)
        from tools.test_evidence import build_test_evidence
        from version import VERSION
        (output / "report.json").write_text(json.dumps({
            "route": "Generate > Video > Open Video Draft > edit/save/reopen",
            "theme": theme, "captures": captures,
            "provenance": build_test_evidence(Path(__file__).resolve().parents[1], VERSION, Path(__file__)),
        }, indent=2), encoding="utf-8")


def test_video_visible_model_choice_has_names_and_exact_saved_ids(
    monkeypatch, tmp_path, qt_test_scope,
):
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QDialogButtonBox
    import core.paths as paths
    from core.model_resource_registry import ModelResourceRegistry, inspect_model_resource
    from core.settings import AppSettings
    from core.video_generation_draft import load_video_draft
    from qt_app import main_window, video_generation_dialog, video_generation_workflow
    from qt_app.model_selector_dialog import ModelSelectorDialog
    from tests.test_model_workspace import model_bytes

    monkeypatch.setenv("TAG_MANAGER_UI_TEST", "1")
    registry_path = tmp_path / "profile" / "model_resources.json"
    (tmp_path / "profile" / "video_generation").mkdir(parents=True)
    for module in (paths, video_generation_workflow):
        monkeypatch.setattr(module, "MODEL_RESOURCES_PATH", registry_path)
    for module in (main_window, video_generation_workflow):
        monkeypatch.setattr(module, "USER_DATA_DIR", tmp_path / "profile")
    registry = ModelResourceRegistry(registry_path)
    model_root = tmp_path / "Synthetic Models"; model_root.mkdir()
    identities = {}
    names = {"transformer": "wan-transformer.safetensors",
             "text_encoder": "umt5-encoder.safetensors", "vae": "wan-vae.safetensors"}
    for slot, role, marker in (("transformer", "checkpoint", b"T"),
                               ("text_encoder", "text_encoder", b"E"),
                               ("vae", "vae", b"V")):
        model = model_root / names[slot]
        model.write_bytes(model_bytes()[:-4] + marker * 4)
        identities[slot] = registry.register(inspect_model_resource(model),
            role=role, family="Wan2.2",
            expected_registry=registry.snapshot()[1])
    # The protected recipe is fixed in production; only this synthetic chooser
    # fixture substitutes matching identities for the three generated files.
    monkeypatch.setattr(video_generation_dialog, "QUALIFIED_MODELS", tuple(
        (slot, identities[slot].removeprefix("sha256:")) for slot in names))
    for name, role, family, marker in (
        ("sdxl-vae.safetensors", "vae", "SDXL", b"S"),
        ("other-wan-vae.safetensors", "vae", "Wan2.2", b"W"),
        ("other-encoder.safetensors", "text_encoder", "Wan2.2", b"Q"),
    ):
        model = model_root / name
        model.write_bytes(model_bytes()[:-4] + marker * 4)
        registry.register(inspect_model_resource(model), role=role, family=family,
            expected_registry=registry.snapshot()[1])
    settings = AppSettings()
    settings.restore_last_dataset = False
    settings.check_dependencies_on_startup = False
    settings.check_updates_on_startup = False
    app = qt_test_scope.app
    capture_root = os.environ.get("COLLECTIGEN_VIDEO_MODEL_CHOICE_CAPTURE_DIR")
    captures = []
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
        theme = os.environ.get("COLLECTIGEN_VIDEO_MODEL_CHOICE_THEME", "dark")
        assert theme in {"dark", "light"}
        apply_theme(app, theme, False)
        visual.OUTPUT = claim_output_directory(Path(capture_root) / theme)

    def capture(widget, name):
        if capture_root:
            import qt_visual_test as visual
            captures.append(visual.capture(app, widget, name,
                1920 if widget is window else 980, 1080 if widget is window else 820))

    def wait(predicate, label, seconds=50):
        deadline = time.monotonic() + seconds
        while not predicate() and time.monotonic() < deadline:
            QTest.qWait(20)
        assert predicate(), label

    def click(button):
        assert button.isVisible() and button.isEnabled(), button.text()
        QTest.mouseClick(button, Qt.LeftButton)

    window = qt_test_scope.show(main_window.TagManagerWindow(
        settings=settings, genuinely_new_profile=False,
    ), size=(1920, 1080))
    nav = next(window.navigation.item(index) for index in range(window.navigation.count())
               if window.navigation.item(index).text() == "Generate")
    QTest.mouseClick(window.navigation.viewport(), Qt.LeftButton,
                     pos=window.navigation.visualItemRect(nav).center())
    wait(lambda: hasattr(window, "generation_page") and window.generation_page.isVisible(),
         "Generate landing")
    page = window.generation_page
    page.media_choice.setFocus()
    QTest.keyClick(page.media_choice, Qt.Key_End)
    assert page.media_choice.currentData() == "video"
    click(page.begin_button)
    wait(lambda: page.retained_workspace("video") is not None, "Video workspace")
    draft = page.retained_workspace("video")
    assert all(name.text() == "None selected" for name in draft.model_names.values())
    draft.positive.setFocus()
    QTest.keyClicks(draft.positive, "A synthetic paper boat on a quiet lake")
    capture(draft, "01_video_model_choice_start")

    def choose(slot, resource_id=None, *, target=None):
        current = draft if target is None else target
        if current.section_bar.currentIndex() != 1:
            QTest.mouseClick(current.section_bar, Qt.LeftButton,
                             pos=current.section_bar.tabRect(1).center())
        errors = []
        deadline = time.monotonic() + 50
        def drive():
            try:
                assert time.monotonic() < deadline, f"Model picker timed out for {slot}"
                selector = next((widget for widget in app.topLevelWidgets()
                    if isinstance(widget, ModelSelectorDialog) and widget.isVisible()), None)
                if selector is None or selector._task is not None:
                    QTimer.singleShot(20, drive); return
                assert selector.required_roles == (("text_encoder", "vae") if slot == "transformer"
                    else ("checkpoint", "text_encoder", "vae"))
                assert {item["resource_id"] for item in selector.selected_resources} == {
                    identity for other, identity in current._models.items()
                    if other != slot and identity
                }
                if slot != "transformer" and current._models["transformer"]:
                    assert next(item["role"] for item in selector.selected_resources
                        if item["resource_id"] == identities["transformer"]) == "checkpoint"
                assert selector.retained_choices.isVisible() == bool(selector.selected_resources)
                assert slot.replace("_", " ").split()[0].casefold() in selector.current_choice.text().casefold()
                assert selector.task_focused and selector.more_options_button.isVisible()
                assert {selector.models.topLevelItem(index).data(0, Qt.UserRole).resource_id
                    for index in range(selector.models.topLevelItemCount())} == {identities[slot]}
                assert "exact qualified Wan2.2" in selector.choice_scope_label
                assert not selector.details_panel.isVisible()
                assert not selector.browser.presentation_controls.isVisible()
                if slot == "vae" and current._models["vae"] == "":
                    assert "Missing selected companion roles: vae" in selector.selection_summary.text()
                    capture(selector, "02a_picker_retains_transformer_and_encoder")
                    selector.more_options_button.click()
                    assert selector.details_panel.isVisible()
                    assert selector.browser.presentation_controls.isVisible()
                    capture(selector, "02a_picker_expert_options_disclosed")
                    selector.more_options_button.click()
                    assert not selector.details_panel.isVisible()
                    assert "Missing selected companion roles: vae" in selector.selection_summary.text()
                if resource_id is None:
                    click(selector.findChild(QDialogButtonBox).button(QDialogButtonBox.Cancel))
                    return
                row = next((selector.models.topLevelItem(index)
                    for index in range(selector.models.topLevelItemCount())
                    if selector.models.topLevelItem(index).data(0, Qt.UserRole).resource_id == resource_id), None)
                if row is None:
                    QTimer.singleShot(20, drive); return
                selector.models.setCurrentItem(row)
                if slot == "vae":
                    assert "Missing selected companion roles" not in selector.selection_summary.text()
                if not selector.use_button.isEnabled():
                    QTimer.singleShot(20, drive); return
                click(selector.use_button)
            except Exception as exc:
                errors.append(exc)
                selector = next((widget for widget in app.topLevelWidgets()
                    if isinstance(widget, ModelSelectorDialog) and widget.isVisible()), None)
                if selector is not None: selector.reject()
        QTimer.singleShot(0, drive)
        current.scroll.ensureWidgetVisible(current.model_buttons[slot])
        click(current.model_buttons[slot])
        assert not errors, errors

    choose("transformer")
    assert draft._models["transformer"] == ""
    assert draft.model_exact_button.isHidden()
    assert draft.positive.toPlainText() == "A synthetic paper boat on a quiet lake"
    capture(draft, "01a_cancelled_picker_keeps_prompt")
    for slot, resource_id in identities.items():
        choose(slot, resource_id)
        assert draft.model_exact_button.isVisible()
        assert draft._models[slot] == resource_id
        assert draft.model_names[slot].text() == names[slot]
        assert draft.model_labels[slot].text() == resource_id
    assert draft.transformer_role.currentData() == "unet"  # An exact model choice does not edit machine preferences.
    assert not draft._setup_dirty()
    choose("vae")
    assert draft._models == identities
    assert draft.positive.toPlainText() == "A synthetic paper boat on a quiet lake"
    capture(draft, "02b_cancel_replacement_keeps_all_models")
    assert not draft.model_exact_button.isChecked()
    capture(draft, "02_readable_selected_models")
    click(draft.model_exact_button)
    assert all(draft.model_labels[slot].isVisible() for slot in identities)
    capture(draft, "03_exact_model_ids_disclosed")
    click(draft.model_exact_button)

    saved_path = tmp_path / "profile" / "video_generation" / "chosen-video.json"
    monkeypatch.setattr(QFileDialog, "getSaveFileName",
        lambda *_args, **_kwargs: (str(saved_path), ""))
    click(draft.save_button)
    wait(lambda: saved_path.is_file() and draft._task is None, "Saved video draft")
    saved = load_video_draft(saved_path)
    assert saved.model_resource_id == identities["transformer"]
    assert saved.resources == (identities["text_encoder"], identities["vae"])
    assert saved.positive_prompt == "A synthetic paper boat on a quiet lake"
    monkeypatch.setattr(QFileDialog, "getOpenFileName",
        lambda *_args, **_kwargs: (str(saved_path), ""))
    click(page.open_video_draft_button)
    wait(lambda: page.retained_workspace("video") is not draft, "Reopened video draft")
    reopened = page.retained_workspace("video")
    assert reopened._models == identities
    assert [reopened.model_names[slot].text() for slot in identities] == list(names.values())
    assert reopened.positive.toPlainText() == saved.positive_prompt
    assert "Reattach" not in reopened.status.text()
    assert "Preview Setup" in reopened.status.text()
    capture(reopened, "04_reopened_readable_models")

    # Continue the same visible route after one selected model changes on disk.
    # Local setup is synthetic; Preview Setup must refuse changed model bytes
    # without discarding the saved request or the other two exact selections.
    from core import comfy_video_runtime
    monkeypatch.setattr(comfy_video_runtime, "SOURCE_FILES", ("main.py",))
    source_root = tmp_path / "synthetic-comfy-source"
    for relative in comfy_video_runtime.SOURCE_FILES:
        file = source_root / relative
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text("synthetic " + relative, encoding="utf-8")
    runtime_root = tmp_path / "synthetic-python-runtime"
    runtime_root.mkdir()
    executable = runtime_root / "python.exe"
    executable.write_bytes(b"synthetic interpreter")
    workspace_parent = tmp_path / "synthetic-owned-runs"
    workspace_parent.mkdir()
    click(reopened.setup_jump_button)
    assert reopened.section_bar.currentIndex() == 2
    for edit, value in (
        (reopened.source_root, source_root),
        (reopened.python_runtime_root, runtime_root),
        (reopened.python_executable, executable),
        (reopened.workspace_root, workspace_parent / "run-1"),
    ):
        reopened.scroll.ensureWidgetVisible(edit)
        edit.setFocus()
        QTest.keyClick(edit, Qt.Key_A, Qt.ControlModifier)
        QTest.keyClicks(edit, str(value))
    vae_file = model_root / names["vae"]
    original_vae_bytes = vae_file.read_bytes()
    vae_file.write_bytes(model_bytes()[:-4] + b"C" * 4)
    reopened.scroll.ensureWidgetVisible(reopened.preview_setup_button)
    click(reopened.preview_setup_button)
    wait(lambda: reopened._task is None, "Changed-model preflight")
    assert "selected VAE file changed" in reopened.status.text()
    assert "Choose registered model" in reopened.status.text()
    assert "Preview Setup again" in reopened.status.text()
    assert reopened._runtime_preview is None
    assert reopened._models == identities
    assert reopened.positive.toPlainText() == saved.positive_prompt
    capture(reopened, "05_changed_vae_refused")
    vae_file.write_bytes(original_vae_bytes)
    choose("vae", identities["vae"], target=reopened)
    assert reopened._models == identities
    assert "not verified" in reopened.runtime_summary.text()
    reopened.scroll.ensureWidgetVisible(reopened.preview_setup_button)
    click(reopened.preview_setup_button)
    wait(lambda: reopened._task is None, "Restored-model preflight")
    assert "all three model files verified" in reopened.status.text()
    assert reopened._runtime_preview is not None
    assert load_video_draft(saved_path).resources == saved.resources
    capture(reopened, "06_reselected_vae_verified")
    reopened.scroll.ensureWidgetVisible(reopened.save_setup_button)
    click(reopened.save_setup_button)
    wait(lambda: reopened._task is None and not reopened._setup_dirty(),
         "Saved synthetic local setup before shell close")
    assert all(not report["issues"] for report in captures)
    if capture_root:
        from tools.test_evidence import build_test_evidence
        from version import VERSION
        output = Path(capture_root) / os.environ.get("COLLECTIGEN_VIDEO_MODEL_CHOICE_THEME", "dark")
        (output / "report.json").write_text(json.dumps({
            "route": "Generate > Video > Choose registered models > Save/Open Video Draft",
            "captures": captures,
            "provenance": build_test_evidence(Path(__file__).resolve().parents[1], VERSION, Path(__file__)),
        }, indent=2), encoding="utf-8")
    assert window.close()
