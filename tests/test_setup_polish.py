from pathlib import Path
import sqlite3
import sys
from time import perf_counter
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import ANY,Mock,call,patch

import pytest

# Dispose each case's owned widgets before later modal/editor cases run.
pytestmark=pytest.mark.usefixtures("qt_test_scope")

from core import (
    AppSettings,CharacterDatabase,ImageAnnotation,ImageRecord,LibraryProfile,
    LibraryRole,LIBRARY_NAMING_IMAGE_HASH,effective_rating,
)
from core.dependencies import DependencyService
from core.organization import OrganizationProfile,OrganizationRouter,default_organization_profile


def test_organization_containers_are_explicit_and_legacy_profiles_keep_old_paths():
    defaults=OrganizationProfile.from_dict({})
    assert defaults.levels==["rating","style","species"]
    assert defaults.known_character_levels==[
        "rating","style","series","character",
    ]
    assert defaults.level_containers=={
        "series":"Specific Character Source",
        "species":"Specific Species",
    }
    assert defaults.fallback_enabled is False
    assert AppSettings().library_move_naming_policy==LIBRARY_NAMING_IMAGE_HASH
    assert not OrganizationProfile.from_dict({"depends_on_tag_order":True}).depends_on_tag_order

    legacy=OrganizationProfile.from_dict({
        "name":"Existing",
        "levels":["species"],
        "use_known_character_route":False,
        "known_character_levels":[],
        "fallback_folder":"Needs Review",
    })
    assert legacy.level_containers=={}
    assert legacy.fallback_enabled is True
    assert legacy.to_dict()["fallback_enabled"] is True
    assert not OrganizationProfile.from_dict({
        "fallback_folder":"Unsorted",
    }).fallback_enabled
    assert "level_containers" in default_organization_profile()
    assert default_organization_profile()["fallback_enabled"] is False

    with TemporaryDirectory() as folder:
        path=Path(folder)/"settings.json"
        settings=AppSettings(); settings.organization_profile=defaults.to_dict(); settings.save(path)
        restored=AppSettings.load(path)
        assert restored.organization_profile["level_containers"]==defaults.level_containers

    with TemporaryDirectory() as folder:
        root=Path(folder); working=root/"working"; working.mkdir()
        database=CharacterDatabase(root/"characters"); database.load()
        image=root/"sample.png"; image.write_bytes(b"x")
        record=ImageRecord(image); record.annotation.custom_groups["species"]=["dragon"]
        record.modified=True; record.save_sidecar(force=True)
        profile=OrganizationProfile(
            levels=["style","species"],use_known_character_route=False,
            fallback_folder="Needs Review",level_containers={"species":"Specific Species"},
        )
        suggestion=OrganizationRouter(working,database,profile).suggest(image)
        assert suggestion.components==["Specific Species","dragon"]
        assert suggestion.destination==working/"Specific Species"/"dragon"
        assert suggestion.missing==[]
        assert suggestion.skipped==["Visual style"]
        assert suggestion.ready

        parent=OrganizationRouter(
            working,database,OrganizationProfile(
                levels=["style"],use_known_character_route=False,
            ),
        ).suggest(image)
        assert parent.destination==working
        assert parent.components==[]
        assert parent.skipped==["Visual style"]
        assert parent.ready

        fallback=OrganizationRouter(
            working,database,OrganizationProfile(
                levels=["style","species"],use_known_character_route=False,
                fallback_enabled=True,fallback_folder="Needs Review",
                level_containers={"species":"Specific Species"},
            ),
        ).suggest(image)
        assert fallback.components==[
            "Needs Review","Specific Species","dragon",
        ]
        assert fallback.missing==["Visual style"]
        assert fallback.skipped==[]
        assert not fallback.ready

        record=ImageRecord(image)
        record.annotation.visual_style.style_tags=[
            "Watercolor","anime","ANIME",
        ]
        record.modified=True; record.save_sidecar(force=True)
        multiple_styles=OrganizationRouter(
            working,database,OrganizationProfile(
                levels=["style"],use_known_character_route=False,
            ),
        ).suggest(image)
        assert multiple_styles.components==["anime and watercolor"]
        assert multiple_styles.destination==working/"anime and watercolor"
        assert multiple_styles.ready

        record.annotation.custom_groups["species"]=["CON"]
        record.modified=True; record.save_sidecar(force=True)
        invalid_value=OrganizationRouter(
            working,database,OrganizationProfile(
                levels=["species"],use_known_character_route=False,
            ),
        ).suggest(image)
        assert invalid_value.destination==working
        assert invalid_value.skipped==["Species"]
        assert "Unsorted" not in invalid_value.components


def test_settings_save_verifies_readback_and_restores_previous_file(monkeypatch,tmp_path):
    path=tmp_path/"settings.json"
    original=AppSettings(working_directory="D:/original")
    original.save(path)
    original_bytes=path.read_bytes()
    changed=AppSettings(working_directory="D:/changed")
    real_read_text=Path.read_text

    def mismatched_readback(target,*args,**kwargs):
        if target==path:
            return '{"working_directory":"not-the-written-payload"}'
        return real_read_text(target,*args,**kwargs)

    monkeypatch.setattr(Path,"read_text",mismatched_readback)
    with pytest.raises(OSError,match="previous settings file was restored"):
        changed.save(path)

    assert path.read_bytes()==original_bytes


def test_settings_distinguish_unset_memory_default_from_explicit_saved_choice(
    tmp_path,
):
    path=tmp_path/"settings.json"
    settings=AppSettings()
    settings.save(path)
    restored=AppSettings.load(path)

    assert restored.joycaption_quantization=="bf16"
    assert restored.joycaption_quantization_explicit is False

    path.write_text('{"joycaption_quantization":"nf4"}',encoding="utf-8")
    upgraded=AppSettings.load(path)
    assert upgraded.joycaption_quantization=="nf4"
    assert upgraded.joycaption_quantization_explicit is True

    path.write_text('{"joycaption_quantization":"bf16"}',encoding="utf-8")
    upgraded=AppSettings.load(path)
    assert upgraded.joycaption_quantization=="bf16"
    assert upgraded.joycaption_quantization_explicit is True


def test_settings_upgrade_short_description_ceiling_to_reviewed_floor(tmp_path):
    import json

    path=tmp_path/"settings.json"
    path.write_text(json.dumps({
        "joycaption_max_new_tokens":100,
        "future_release_setting":{"preserve":True},
    }),encoding="utf-8")

    settings=AppSettings.load(path)

    assert settings.joycaption_max_new_tokens==256
    assert settings._extra["future_release_setting"]=={"preserve":True}
    settings.save(path)
    payload=json.loads(path.read_text(encoding="utf-8"))
    assert payload["joycaption_max_new_tokens"]==256
    assert payload["future_release_setting"]=={"preserve":True}

@pytest.fixture
def setup_page(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from qt_app.pages import SetupPage
    from core import WD_TAGGER_MODELS
    from core import dependencies

    def optional_component_site(value):
        path=Path(value).resolve(strict=False)
        return path.name.casefold()=="python" and path.parent.name.casefold()=="optional-components"

    monkeypatch.setattr(
        sys,"path",[value for value in sys.path if not optional_component_site(value)],
    )
    monkeypatch.setattr(dependencies,"OPTIONAL_COMPONENT_ROOT",tmp_path/"optional-components")
    monkeypatch.setattr(
        dependencies,"LEGACY_OPTIONAL_COMPONENT_INVENTORY",tmp_path/"legacy-components.json",
    )

    app=QApplication.instance() or QApplication([])
    settings=AppSettings(ai_models_directory=str(tmp_path/"models")); settings.save=Mock()
    for model_id in settings.enabled_wd_taggers:
        model_dir=Path(settings.ai_models_directory)/WD_TAGGER_MODELS[model_id][1]
        model_dir.mkdir(parents=True); (model_dir/"model.onnx").write_bytes(b"model")
        (model_dir/"selected_tags.csv").write_text("name,category\n",encoding="utf-8")
    page=SetupPage(settings); page.resize(1100,700); page.show(); app.processEvents()
    yield app,page,settings
    page.close(); app.processEvents()


def test_setup_uses_named_root_sections_and_job_specific_subsections(setup_page):
    app,page,_settings=setup_page

    assert [
        page.sections.tabText(index) for index in range(page.sections.count())
    ]==[
        "Getting Started","Libraries & Storage","Appearance & Accessibility",
        "AI Tools & Models","Components & Downloads","Performance & Quality",
        "Updates & Startup",
    ]
    assert page.sections.tabBar().isHidden()
    assert page.settings_navigation is page.navigator
    assert [
        page.ai_sections.tabText(index)
        for index in range(page.ai_sections.count())
    ]==["Analyze Tags","Describe Images","Model Memory","Generate && Remix","Upscale && Restore","Model Locations"]

    page.show_section("ai","descriptions")
    assert page.settings_navigation.current_section=="ai_models_runtime"
    assert page.sections.currentIndex()==3
    assert page.ai_sections.currentIndex()==1
    page.show_section("library","organization")
    assert page.settings_navigation.current_section=="libraries_storage"
    assert page.sections.currentIndex()==1
    page.show_section("performance_quality")
    assert page.settings_navigation.current_section=="performance_quality"
    assert page.sections.currentIndex()==5

    opened=Mock(); page.open_automation.connect(opened)
    page.show_section("maintenance","knowledge"); app.processEvents()
    opened.assert_called_once_with("knowledge_packs",None)


def test_setup_workflow_defaults_route_without_saving_or_losing_ai_draft(setup_page):
    app,page,settings=setup_page
    page.wd_batch_size.setValue(page.wd_batch_size.value()+1)
    pending=page._ai_control_values()
    opened=Mock(); page.open_automation.connect(opened)
    settings.save.reset_mock()
    page.workflow_default_buttons["prepare"].click()
    opened.assert_called_once_with("automation.prepare",None)
    page.workflow_default_buttons["automation"].click()
    assert opened.call_args==call("automation.behavior.ai",None)
    page.workflow_default_buttons["training"].click()
    assert page.settings_navigation.current_section=="components_downloads"
    assert page.component_sections.currentIndex()==page._subsection_indexes["components"]["training"]
    page.workflow_default_buttons["generation"].click()
    assert page.ai_sections.currentIndex()==page._subsection_indexes["ai"]["generation"]
    assert page.analysis_status_panel.isHidden()
    page.workflow_default_buttons["analysis"].click()
    assert page.ai_sections.currentIndex()==page._subsection_indexes["ai"]["descriptions"]
    assert not page.analysis_status_panel.isHidden()
    page.settings_navigation.search.setText("comfyui")
    page.settings_navigation._activate_first_result(); app.processEvents()
    assert page.video_setup_button.isVisible()
    assert page._ai_control_values()==pending
    assert page.has_unsaved_changes()
    settings.save.assert_not_called()


def test_setup_video_route_uses_canonical_draft_and_opens_local_setup(setup_page):
    _app,page,settings=setup_page
    with patch("qt_app.video_generation_workflow.open_video_generation_workspace") as opened:
        page.open_video_setup()
    dialog=Mock()
    assert opened.call_args.args==(page,)
    opened.call_args.kwargs["on_opened"](dialog)
    dialog.show_local_setup.assert_called_once_with()
    settings.save.assert_not_called()


def test_setup_immediate_preference_failure_restores_controls_without_publishing(setup_page):
    _app,page,settings=setup_page
    page.wd_batch_size.setValue(page.wd_batch_size.value()+1)
    draft=page._ai_control_values()
    previous=tuple(settings.gallery_hidden_ratings)
    content_changed=Mock(); page.content_level_changed.connect(content_changed)
    tooltips_changed=Mock(); page.tooltips_changed.connect(tooltips_changed)
    settings.save.side_effect=OSError("disk unavailable")
    with patch("qt_app.pages.QMessageBox.critical") as critical:
        page.hidden_ratings["general"].setChecked("general" not in previous)
    assert tuple(settings.gallery_hidden_ratings)==previous
    assert page.hidden_ratings["general"].isChecked()==("general" in previous)
    assert page._ai_control_values()==draft and page.has_unsaved_changes()
    content_changed.assert_not_called(); tooltips_changed.assert_not_called()
    critical.assert_called_once()
    settings.save.side_effect=None
    page.hidden_ratings["general"].setChecked("general" not in previous)
    content_changed.assert_called_once()


@pytest.mark.parametrize("key",["update_channel","check_updates_on_startup"])
def test_setup_update_preference_failure_restores_saved_choice(setup_page,key):
    _app,page,settings=setup_page
    previous=getattr(settings,key)
    settings.save.side_effect=OSError("disk unavailable")
    with patch("qt_app.pages.QMessageBox.critical"):
        if key=="update_channel":
            page.update_channel.setCurrentIndex((page.update_channel.currentIndex()+1)%page.update_channel.count())
            assert page.update_channel.currentData()==previous
        else:
            page.check_updates_on_startup.setChecked(not previous)
            assert page.check_updates_on_startup.isChecked()==previous
    assert getattr(settings,key)==previous


def test_setup_immediate_preferences_persist_before_notification_and_reopen(setup_page,tmp_path):
    _app,page,settings=setup_page
    path=tmp_path/"preferences.json"
    settings.save=lambda:AppSettings.save(settings,path)
    observed=[]
    page.tooltips_changed.connect(lambda value:observed.append(AppSettings.load(path).show_tooltips))
    page.show_tooltips.setChecked(not settings.show_tooltips)
    assert observed==[settings.show_tooltips]
    assert AppSettings.load(path).show_tooltips==page.show_tooltips.isChecked()


def test_setup_content_preference_has_one_write_before_shell_refresh(setup_page):
    _app,page,settings=setup_page
    from qt_app.main_window import TagManagerWindow
    order=[]
    shell=SimpleNamespace(settings=settings,findChildren=lambda cls:[],
        content_safety=SimpleNamespace(clear_session_reveals=Mock()),
        state=SimpleNamespace(dataset=SimpleNamespace(images=[])),
        request_content_safety=lambda paths:order.append("refresh"))
    settings.save=Mock(side_effect=lambda:order.append("save"))
    page.content_level_changed.connect(lambda value:TagManagerWindow.change_content_level(shell,value))
    page.hidden_ratings["general"].setChecked(not page.hidden_ratings["general"].isChecked())
    settings.save.assert_called_once()
    assert order==["save","refresh"]


@pytest.mark.parametrize("key",["ui_theme","color_blind_mode","show_tooltips"])
def test_setup_appearance_saves_once_before_shell_effects_and_recovers_failure(setup_page,key):
    _app,page,settings=setup_page
    from qt_app.main_window import TagManagerWindow
    shell=SimpleNamespace(settings=settings)
    previous=getattr(settings,key)
    order=[]
    settings.save=Mock(side_effect=lambda:order.append("save"))
    with patch("qt_app.main_window.apply_theme",side_effect=lambda app,theme,mode:order.append("theme") or theme), \
         patch("qt_app.main_window.refresh_all_tag_appearance_chips"), \
         patch("qt_app.tooltips.apply_tooltip_policy",side_effect=lambda app,value:order.append("tooltips") or value):
        if key=="ui_theme":
            page.theme_changed.connect(lambda value:TagManagerWindow.change_theme(shell,value))
            change=lambda:page.theme.setCurrentIndex((page.theme.currentIndex()+1)%page.theme.count())
            current=lambda:page.theme.currentData()
        elif key=="color_blind_mode":
            page.color_blind_changed.connect(lambda value:TagManagerWindow.change_color_blind_mode(shell,value))
            change=lambda:page.color_blind.setChecked(not previous)
            current=lambda:page.color_blind.isChecked()
        else:
            page.tooltips_changed.connect(lambda value:TagManagerWindow.change_tooltips(shell,value))
            change=lambda:page.show_tooltips.setChecked(not previous)
            current=lambda:page.show_tooltips.isChecked()
        settings.save.side_effect=OSError("disk unavailable")
        with patch("qt_app.pages.QMessageBox.critical"):
            change()
        assert getattr(settings,key)==previous and current()==previous
        assert order==[]
        settings.save.reset_mock()
        settings.save.side_effect=lambda:order.append("save")
        change()
        settings.save.assert_called_once()
        assert order==["save","tooltips" if key=="show_tooltips" else "theme"]


def test_component_inventory_delivery_uses_worker_service_once_on_live_setup_page(
    setup_page,monkeypatch,
):
    """The embedded panel signal reuses the worker authority during delivery."""
    app,page,settings=setup_page
    import qt_app.pages as module

    prepared=DependencyService(settings)
    prepared.component_pack_available=Mock(
        side_effect=AssertionError("delivery must use the prepared pack result"),
    )
    delivered=Mock()
    page._refresh_ai_availability=delivered
    page._dirty_sections.add("ai")
    committed=dict(page._committed_section_values["ai"])
    class NoFreshService(DependencyService):
        def __init__(self,*_args,**_kwargs):
            raise AssertionError("delivery must not construct a new service")

    monkeypatch.setattr(module,"DependencyService",NoFreshService)

    page._component_inventory_complete((prepared,None,False))
    app.processEvents()

    assert page.dependency_panel.service is prepared
    delivered.assert_called_once_with(prepared)
    prepared.component_pack_available.assert_not_called()
    assert "ai" in page._dirty_sections
    assert page._committed_section_values["ai"]==committed


def test_setup_persists_opt_in_startup_update_check(setup_page):
    app,page,settings=setup_page
    assert not settings.check_updates_on_startup
    page.check_updates_on_startup.setEnabled(True)

    page.check_updates_on_startup.setChecked(True)
    app.processEvents()

    assert settings.check_updates_on_startup
    settings.save.assert_called()


def test_update_dialog_displays_verified_release_notes(setup_page):
    from PySide6.QtWidgets import QLabel,QTextBrowser
    from qt_app.update_dialog import UpdateAvailableDialog

    _app,page,_settings=setup_page
    dialog=UpdateAvailableDialog(
        "0.88.0-alpha.2","beta","# Changes\n\n- Safer updates",page,
    )
    try:
        notes=dialog.findChild(QTextBrowser)
        assert notes is not None
        assert "Changes" in notes.toPlainText()
        assert "Safer updates" in notes.toPlainText()
        assert any(
            "0.88.0-alpha.2" in label.text()
            for label in dialog.findChildren(QLabel)
        )
        heading=" ".join(label.text() for label in dialog.findChildren(QLabel))
        assert "prerelease (currently alpha) channel" in heading
        assert "beta channel" not in heading
    finally:
        dialog.close()


def test_setup_keeps_models_in_setup_and_behavior_in_automation(setup_page):
    app,page,_settings=setup_page

    page.show_section("ai","overview"); app.processEvents()
    assert not page.open_automation_behavior_button.isVisible()
    assert not page.saved_automation_status.isVisible()
    assert not page.automation_mode.isVisible()

    page.show_section("ai","sdxl"); app.processEvents()
    assert page.tag_model_panel.isVisible()
    assert page.tagger_toggle.isVisible()
    assert not page.tagger_toggle.isChecked()
    assert not page.tagger_panel.isVisible()
    assert "WD EVA02 Large v3" in page.tag_model_status.text()
    page.tagger_toggle.setChecked(True); app.processEvents()
    assert page.tagger_panel.isVisible()
    assert page.tagger_panel.title()=="Model Choices and Runtime"
    assert page.tagger_panel.parentWidget() is page.tag_model_panel
    assert not page.tag_generation.isVisible()
    assert not page.tag_changes.isVisible()
    assert not page.tag_defaults.isVisible()

    page.show_section("ai","descriptions"); app.processEvents()
    assert page.description_defaults.isVisible()
    assert not page.joy_benchmark_panel.isVisible()
    page.description_tasks_nav.setCurrentRow(1); app.processEvents()
    assert page.joy_benchmark_panel.isVisible()
    assert page.choose_registered_captioner.isVisible()
    assert not page.choose_registered_captioner.geometry().intersects(page.joy_quantization.geometry())
    page.description_tasks_nav.setCurrentRow(0); app.processEvents()
    assert page.description_defaults.isVisible()
    assert page.advanced_toggle.parentWidget() is page.description_defaults
    assert page.advanced_ai.parentWidget() is page.description_defaults
    description_layout=page.description_defaults.layout()
    preset_row=description_layout.getItemPosition(
        description_layout.indexOf(page.description_preset)
    )[0]
    instructions_row=description_layout.getItemPosition(
        description_layout.indexOf(page.joy_prompt)
    )[0]
    tokens_row=description_layout.getItemPosition(
        description_layout.indexOf(page.joy_tokens)
    )[0]
    advanced_row=description_layout.getItemPosition(
        description_layout.indexOf(page.advanced_toggle)
    )[0]
    assert preset_row<instructions_row<tokens_row<advanced_row
    assert not page.description_generation.isVisible()
    assert not page.description_changes.isVisible()


def test_tag_model_disclosure_preserves_choice_and_search_focus(setup_page):
    app,page,_settings=setup_page
    page.show_section("ai","sdxl"); app.processEvents()
    assert not page.tagger_toggle.isChecked()
    assert "Using WD EVA02 Large v3" in page.tag_model_status.text()
    page.tagger_toggle.setChecked(True)
    selected=next(control for control in page.wd_taggers.values() if control.isChecked())
    selected.setChecked(False); app.processEvents()
    assert "None selected (pending)" in page.tag_model_status.text()
    selected.setChecked(True); app.processEvents()
    assert "Using WD EVA02 Large v3" in page.tag_model_status.text()
    assert not page.has_unsaved_changes()
    page.show_section("ai","descriptions")
    page.show_section("ai","sdxl")
    page._refresh_ai_availability(stage_recommendation=False)
    app.processEvents()
    assert page.tagger_toggle.isChecked()
    page.tagger_toggle.setChecked(False)
    page._focus_ai_setting(page.wd_provider)
    app.processEvents()
    assert page.tagger_toggle.isChecked()
    assert page.wd_provider.hasFocus()


def test_tag_model_disclosure_handles_no_selection_and_no_installed_models(
    setup_page,tmp_path,
):
    from qt_app.pages import SetupPage

    app,_page,settings=setup_page
    no_selection=AppSettings(ai_models_directory=settings.ai_models_directory)
    no_selection.enabled_wd_taggers=[]
    no_selection.save=Mock()
    page=SetupPage(no_selection)
    page.show(); page.show_section("ai","sdxl"); app.processEvents()
    try:
        assert page.tagger_toggle.isChecked()
        assert page.tagger_panel.isVisible()
        assert "None selected. Choose Tag Models and Runtime" in page.tag_model_status.text()
        model_id,control=next(
            (model_id,control) for model_id,control in page.wd_taggers.items()
            if control.isEnabled()
        )
        control.click(); app.processEvents()
        assert "Pending selection" in page.tag_model_status.text()
        assert page.save_ai_button.isEnabled()
        page.save_ai_button.click(); app.processEvents()
        assert model_id in no_selection.enabled_wd_taggers
        no_selection.save.assert_called()
        page.show_section("ai","descriptions")
        page.show_section("ai","sdxl"); app.processEvents()
        assert "Pending selection" not in page.tag_model_status.text()
        assert str(control.property("modelLabel")) in page.tag_model_status.text()
    finally:
        page.close(); app.processEvents()

    no_models=AppSettings(ai_models_directory=str(tmp_path/"empty-models"))
    no_models.save=Mock()
    page=SetupPage(no_models)
    page.show(); page.show_section("ai","sdxl"); app.processEvents()
    try:
        assert not page.tagger_toggle.isChecked()
        assert not page.tagger_panel.isVisible()
        assert "No models ready. Manage AI Tag Components" in page.tag_model_status.text()
        assert page.manage_tag_components_button.isVisible()
    finally:
        page.close(); app.processEvents()


def test_real_shell_ai_tag_choice_saves_reopens_and_discards_expert_edit(
    monkeypatch,tmp_path,qt_test_scope,
):
    """Visible Setup route with isolated synthetic models and saved settings."""
    import json
    import os
    from PySide6.QtCore import QPoint,Qt,QTimer
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication,QMessageBox,QPushButton,QScrollArea
    from core import WD_TAGGER_MODELS,paths
    from core import dependencies
    from qt_app import dataset_page,main_window
    from qt_app.main_window import TagManagerWindow

    monkeypatch.setenv("TAG_MANAGER_UI_TEST","1")
    monkeypatch.setattr(paths,"USER_DATA_DIR",tmp_path)
    monkeypatch.setattr(dataset_page,"USER_DATA_DIR",tmp_path)
    monkeypatch.setattr(dependencies,"OPTIONAL_COMPONENT_ROOT",tmp_path/"optional-components")
    monkeypatch.setattr(dependencies,"LEGACY_OPTIONAL_COMPONENT_INVENTORY",tmp_path/"legacy-components.json")
    settings_path=tmp_path/"settings.json"
    monkeypatch.setattr(main_window,"SETTINGS_PATH",settings_path)
    selected_id=next(iter(WD_TAGGER_MODELS))
    extra_id=next(model_id for model_id in WD_TAGGER_MODELS if model_id!=selected_id)
    models=tmp_path/"models"
    for model_id in (selected_id,extra_id):
        folder=models/WD_TAGGER_MODELS[model_id][1]
        folder.mkdir(parents=True)
        (folder/"model.onnx").write_bytes(b"synthetic model")
        (folder/"selected_tags.csv").write_text("name,category\n",encoding="utf-8")
    settings=AppSettings(ai_models_directory=str(models))
    settings.enabled_wd_taggers=[selected_id]
    settings.check_dependencies_on_startup=False
    settings.check_updates_on_startup=False
    settings.restore_last_dataset=False
    settings.save(settings_path)
    settings.save=lambda:AppSettings.save(settings,settings_path)
    app=qt_test_scope.app
    capture_dir=os.environ.get("COLLECTIGEN_AI_TAG_JOURNEY_CAPTURE_DIR")
    captures=[]
    if capture_dir:
        import qt_visual_test as visual
        from PySide6.QtGui import QFont,QFontDatabase
        from qt_app.theme import apply_theme
        if os.name=="nt":
            fonts=Path(os.environ.get("WINDIR","C:/Windows"))/"Fonts"
            for name in ("segoeui.ttf","segoeuib.ttf"):
                assert QFontDatabase.addApplicationFont(str(fonts/name))>=0
            app.setFont(QFont("Segoe UI",10))
        apply_theme(app,"dark",False)
        output=Path(capture_dir); output.mkdir(parents=True,exist_ok=True)
        monkeypatch.setattr(visual,"OUTPUT",output)

    def capture(widget,name):
        if capture_dir:
            captures.append(visual.capture(app,widget,name,1220,850))

    def click(widget):
        assert widget is not None and widget.isVisible() and widget.isEnabled()
        QTest.mouseClick(widget,Qt.LeftButton)

    def list_item(view,label):
        item=next(view.item(i) for i in range(view.count()) if label in view.item(i).text())
        view.scrollToItem(item)
        QTest.mouseClick(view.viewport(),Qt.LeftButton,pos=view.visualItemRect(item).center())

    def ai_tags(window):
        list_item(window.navigation,"Setup")
        page=window.setup_page
        until=perf_counter()+10
        while getattr(page,"_component_inventory_task",None) is not None and perf_counter()<until:
            app.processEvents(); QTest.qWait(10)
        assert getattr(page,"_component_inventory_task",None) is None
        list_item(page.navigator.section_list,"AI Tools & Models")
        tabs=page.ai_sections.tabBar()
        index=next(i for i in range(tabs.count()) if tabs.tabText(i)=="Analyze Tags")
        QTest.mouseClick(tabs,Qt.LeftButton,pos=tabs.tabRect(index).center())
        qt_test_scope.settle()
        until=perf_counter()+10
        while "checking" in page.overview_tag_status.text().lower() and perf_counter()<until:
            app.processEvents(); QTest.qWait(10)
        assert "checking" not in page.overview_tag_status.text().lower()
        return page

    def reveal(page,widget):
        parent=widget.parentWidget()
        while parent is not None:
            if isinstance(parent,QScrollArea):
                parent.ensureWidgetVisible(widget)
            parent=parent.parentWidget()
        qt_test_scope.settle()
        assert widget.isVisible()

    window=None
    try:
        window=qt_test_scope.show(TagManagerWindow(settings=settings,genuinely_new_profile=False))
        page=ai_tags(window)
        assert WD_TAGGER_MODELS[selected_id][0] in page.tag_model_status.text()
        assert not page.tagger_toggle.isChecked()
        capture(window,"ai_tag_saved_start")
        click(page.tagger_toggle)
        choice=page.wd_taggers[extra_id]
        reveal(page,choice)
        QTest.mouseClick(choice,Qt.LeftButton,pos=QPoint(8,choice.height()//2))
        qt_test_scope.settle()
        assert choice.isChecked()
        assert "Pending selection" in page.tag_model_status.text()
        assert page.save_ai_button.isVisible() and page.save_ai_button.isEnabled()
        capture(window,"ai_tag_pending_choice")
        reveal(page,page.save_ai_button)
        click(page.save_ai_button)
        assert not page.has_unsaved_changes()
        saved=AppSettings.load(settings_path)
        assert saved.enabled_wd_taggers==[selected_id,extra_id]
        window.close(); assert not window.isVisible()

        saved.save=lambda:AppSettings.save(saved,settings_path)
        window=qt_test_scope.show(TagManagerWindow(settings=saved,genuinely_new_profile=False))
        page=ai_tags(window)
        assert WD_TAGGER_MODELS[extra_id][0] in page.tag_model_status.text()
        assert "Pending" not in page.tag_model_status.text()
        capture(window,"ai_tag_saved_reopened")
        click(page.tagger_toggle)
        reveal(page,page.wd_batch_size)
        before=page.wd_batch_size.value()
        page.wd_batch_size.setFocus()
        QTest.keyClick(page.wd_batch_size,Qt.Key_Up)
        assert page.wd_batch_size.value()==before+1
        capture(window,"ai_tag_expert_runtime")
        tabs=page.ai_sections.tabBar()
        descriptions=next(i for i in range(tabs.count()) if tabs.tabText(i)=="Describe Images")
        tags=next(i for i in range(tabs.count()) if tabs.tabText(i)=="Analyze Tags")
        QTest.mouseClick(tabs,Qt.LeftButton,pos=tabs.tabRect(descriptions).center())
        QTest.mouseClick(tabs,Qt.LeftButton,pos=tabs.tabRect(tags).center())
        assert page.tagger_toggle.isChecked()
        assert page.wd_batch_size.value()==before+1
        capture(window,"ai_tag_expert_pending_return")
        chosen=[]
        def discard_pending():
            modal=QApplication.activeModalWidget()
            assert isinstance(modal,QMessageBox)
            button=modal.findChild(QPushButton,"discardPendingSetupChanges")
            capture(modal,"ai_tag_discard_review")
            chosen.append("discard")
            click(button)
        QTimer.singleShot(0,discard_pending)
        list_item(window.navigation,"Dashboard")
        assert chosen==["discard"]
        assert AppSettings.load(settings_path).wd_batch_size==before
        page=ai_tags(window)
        assert page.wd_batch_size.value()==before
        assert WD_TAGGER_MODELS[extra_id][0] in page.tag_model_status.text()
        capture(window,"ai_tag_discarded_return")
        assert not page.has_unsaved_changes()
        if capture_dir:
            (Path(capture_dir)/"report.json").write_text(
                json.dumps({"captures":captures},indent=2),encoding="utf-8",
            )
    finally:
        if window is not None and window.isVisible():
            if window.setup_page.has_unsaved_changes():
                def discard_for_cleanup():
                    modal=QApplication.activeModalWidget()
                    if isinstance(modal,QMessageBox):
                        button=modal.findChild(QPushButton,"discardPendingSetupChanges")
                        if button is not None:
                            QTest.mouseClick(button,Qt.LeftButton)
                QTimer.singleShot(0,discard_for_cleanup)
            window.close()

def test_setup_related_policy_links_are_specific_and_do_not_write(setup_page):
    app,page,settings=setup_page
    opened=Mock(); page.open_automation.connect(opened)
    page.show_section("libraries_storage"); app.processEvents()
    settings.save.reset_mock()

    assert page.open_scan_scope_policy_button.isVisible()
    assert page.open_scan_scope_policy_button.text()=="Open Scan Scope Policy…"
    page.open_scan_scope_policy_button.click()
    page.open_evidence_intake_button.click()
    page.open_organization_policy_button.click()
    app.processEvents()

    assert opened.call_args_list==[
        call("automation.library_checks.scope",None),
        call("automation.evidence.intake",None),
        call("automation.organization",None),
    ]
    settings.save.assert_not_called()


def test_setup_search_opens_the_exact_runtime_or_advanced_control(setup_page):
    from PySide6.QtCore import Qt

    app,page,_settings=setup_page
    navigator=page.settings_navigation

    navigator.search.setText("GPU number"); app.processEvents()
    gpu_item=next(
        navigator.section_list.item(index)
        for index in range(navigator.section_list.count())
        if navigator.section_list.item(index).text().startswith(
            "AI Description GPU number"
        )
    )
    navigator.section_list.setCurrentItem(gpu_item); app.processEvents()
    assert navigator.current_section=="ai_models_runtime"
    assert page.ai_sections.currentIndex()==1
    assert page.description_tasks_nav.currentItem().text()=="Model & Device"
    assert page.joy_gpu.hasFocus()
    assert not page.advanced_toggle.isChecked()

    navigator.search.setText("repetition penalty"); app.processEvents()
    repetition_item=next(
        navigator.section_list.item(index)
        for index in range(navigator.section_list.count())
        if navigator.section_list.item(index).text().startswith(
            "Description repetition penalty"
        )
    )
    navigator.section_list.setCurrentItem(repetition_item); app.processEvents()
    assert page.description_tasks_nav.currentItem().text()=="Description Style"
    assert page.advanced_toggle.isChecked()
    assert page.joy_repetition.hasFocus()

    for query,control in (
        ("AI Tag execution device",page.wd_provider),
        ("Always blur Explicit images",page.hidden_ratings["explicit"]),
        ("Choose local ExifTool",page.dependency_panel.local_exiftool_button),
        ("Set up Metadata support",page.dependency_panel.exif_button),
    ):
        navigator.search.setText(query); app.processEvents()
        matching=[
            navigator.section_list.item(index).data(Qt.UserRole)
            for index in range(navigator.section_list.count())
            if navigator.section_list.item(index).text().startswith(query)
        ]
        assert matching and matching[0].control is control

    navigator.search.setText(str(page.settings.ai_models_directory))
    app.processEvents()
    assert navigator.section_list.count()==0


def test_setup_hands_dataset_export_content_policy_to_automation(setup_page):
    app,page,settings=setup_page
    opened=Mock(); page.open_automation.connect(opened)
    page.show_section("general","appearance"); app.processEvents()

    assert page.open_export_content_policy_button.isVisible()
    previous=settings.export_content_level
    settings.save.reset_mock()
    page.open_export_content_policy_button.click(); app.processEvents()

    opened.assert_called_once_with("automation.export_content",None)
    settings.save.assert_not_called()
    assert settings.export_content_level==previous


def test_setup_memory_policy_saves_once_and_failed_save_preserves_draft(setup_page):
    app,page,settings=setup_page
    configure=Mock(); page.state=SimpleNamespace(configure_ai_runtimes=configure)
    page.ai_memory.mode.setCurrentIndex(page.ai_memory.mode.findData("keep_warm"))
    page.ai_memory.idle.setValue(15)
    assert settings.ai_runtime_mode=="on_demand"
    assert "ai" in page._dirty_sections
    assert page.save_ai()
    assert settings.ai_runtime_mode=="keep_warm" and settings.ai_runtime_idle_minutes==15
    configure.assert_called_once_with()
    page.ai_memory.mode.setCurrentIndex(page.ai_memory.mode.findData("preload"))
    settings.save.side_effect=OSError("synthetic write refusal")
    with patch("qt_app.pages.QMessageBox.critical"):
        assert not page.save_ai()
    assert settings.ai_runtime_mode=="keep_warm"
    assert page.ai_memory.mode.currentData()=="preload"
    assert configure.call_count==1
    settings.save.side_effect=None
    page._set_ai_control_values(page._committed_section_values["ai"])
    page._clear_dirty("ai")


def test_setup_model_save_preserves_behavior_saved_in_automation(setup_page):
    from core import WD_TAGGER_MODELS

    app,page,settings=setup_page
    additional_model=next(
        model_id for model_id in page.wd_taggers
        if model_id not in settings.enabled_wd_taggers
    )
    model_dir=(
        Path(settings.ai_models_directory)/WD_TAGGER_MODELS[additional_model][1]
    )
    model_dir.mkdir(parents=True)
    (model_dir/"model.onnx").write_bytes(b"model")
    (model_dir/"selected_tags.csv").write_text(
        "name,category\n",encoding="utf-8",
    )
    page.wd_taggers[additional_model].setEnabled(True)
    page.wd_taggers[additional_model].setChecked(True)
    settings.wd_general_threshold=0.61
    settings.prepare_tag_vote_minimum=3
    settings.prepare_external_evidence_vote=False

    page.sync_automation_behavior()
    app.processEvents()
    assert "ai" in page._dirty_sections
    assert page.wd_taggers[additional_model].isChecked()
    page.wd_batch_size.setValue(page.wd_batch_size.value()+1)

    assert page.save_ai()
    assert additional_model in settings.enabled_wd_taggers
    assert settings.wd_general_threshold==pytest.approx(0.61)
    assert settings.prepare_tag_vote_minimum==3
    assert settings.prepare_external_evidence_vote is False


def test_setup_model_save_round_trips_every_automation_policy_key(
    setup_page,tmp_path,
):
    from core import AUTOMATION_BEHAVIOR_SETTING_KEYS

    app,page,settings=setup_page
    path=tmp_path/"actual-settings.json"
    settings.prepare_read_external_evidence=False
    settings.ingest_create_duplicate_fingerprints=False
    settings.prepare_ai_skip_value=23
    settings.prepare_ai_skip_unit="hours"
    page.sync_automation_behavior(); app.processEvents()
    page.wd_batch_size.setValue(page.wd_batch_size.value()+1)
    expected_batch=page.wd_batch_size.value()
    settings.save=lambda:AppSettings.save(settings,path)

    assert page.save_ai()
    restored=AppSettings.load(path)

    assert restored.wd_batch_size==expected_batch
    assert restored.prepare_read_external_evidence is False
    assert restored.ingest_create_duplicate_fingerprints is False
    assert restored.prepare_ai_skip_value==23
    assert restored.prepare_ai_skip_unit=="hours"
    assert page._automation_behavior_values=={
        key:getattr(restored,key) for key in AUTOMATION_BEHAVIOR_SETTING_KEYS
    }
    assert "ai" not in page._dirty_sections


def test_setup_library_cannot_take_over_retained_fast_storage(setup_page, tmp_path, monkeypatch):
    from core.model_resource_registry import ModelResourceRegistry
    from core.model_workspace import ModelWorkspace
    _app, page, settings = setup_page
    registry = ModelResourceRegistry(tmp_path / "resources.json")
    service = ModelWorkspace(registry)
    old_fast = tmp_path / "old-fast"
    service.save_destinations(str(tmp_path / "archive"), {}, expected_registry=registry.snapshot()[1],
        storage_policy={"mode": "tiered", "fast_root": str(old_fast), "cache_limit_bytes": 2**30})
    service.save_destinations(str(tmp_path / "archive"), {}, expected_registry=registry.snapshot()[1],
        storage_policy={"mode": "single", "fast_root": ""})
    page.folder_locations.registry = registry
    previous = (settings.library_profiles[:], settings.active_library_id, settings.working_directory,
                settings.library_scope_ids[:], settings.recent_directories[:])
    profile = LibraryProfile.create("Conflicting library", old_fast / "images", LibraryRole.LOCAL_ONLY)
    page.library_registry.add(profile)
    warning = Mock()
    monkeypatch.setattr("qt_app.pages.QMessageBox.warning", warning)
    settings.save.reset_mock()
    assert not page._persist_library_registry(active_library_id=profile.stable_id)
    settings.save.assert_not_called()
    assert "separate" in warning.call_args.args[-1]
    assert (settings.library_profiles, settings.active_library_id, settings.working_directory,
            settings.library_scope_ids, settings.recent_directories) == previous
    assert page.library_registry.get(profile.stable_id) is None
    assert not old_fast.exists()


def test_setup_failed_library_publication_restores_settings_and_selection(setup_page, tmp_path, monkeypatch):
    _app, page, settings = setup_page
    profile = LibraryProfile.create("New library", tmp_path / "new-library", LibraryRole.LOCAL_ONLY)
    page.library_registry.add(profile)
    previous = (settings.library_profiles[:], settings.active_library_id, settings.working_directory,
                settings.library_scope_ids[:], settings.recent_directories[:])
    settings.save.side_effect = OSError("Synthetic publication failure")
    monkeypatch.setattr("qt_app.pages.QMessageBox.warning", Mock())
    assert not page._persist_library_registry(active_library_id=profile.stable_id)
    assert (settings.library_profiles, settings.active_library_id, settings.working_directory,
            settings.library_scope_ids, settings.recent_directories) == previous
    assert page.library_registry.get(profile.stable_id) is None
    settings.save.side_effect = None


def test_setup_saves_simple_preferences_immediately_and_marks_coordinated_changes(setup_page):
    _app,page,settings=setup_page
    settings.save.reset_mock()

    page.restore_last.setChecked(not page.restore_last.isChecked())
    settings.save.assert_called()
    assert not page.has_unsaved_changes()

    page.sections.setCurrentIndex(1)
    settings.save.reset_mock()
    profile=LibraryProfile.create(
        "Private Library",Path(settings.ai_models_directory).parent/"private",
        LibraryRole.LOCAL_ONLY,
    )
    page.library_registry.add(profile)
    page._persist_library_registry(active_library_id=profile.stable_id)
    settings.save.assert_called_once()
    assert settings.working_directory==profile.root
    assert settings.active_library_id==profile.stable_id
    assert page.library_table.rowCount()==1
    assert page.library_table.item(0,3).text()=="Default • Included"
    assert not page.has_unsaved_changes()

    settings.save.reset_mock()
    with patch("qt_app.pages.QFileDialog.getExistingDirectory",return_value="D:/browsed"):
        page.choose_storage("problems_directory")
    settings.save.assert_called_once()
    assert settings.problems_directory=="D:/browsed"

    settings.save.reset_mock(); opened=Mock(); page.open_automation.connect(opened)
    page.show_section("library","organization"); _app.processEvents()
    page.open_organization_policy_button.click(); _app.processEvents()
    opened.assert_called_once_with("automation.organization",None)
    settings.save.assert_not_called()
    assert not page.has_unsaved_changes()

    page.show_section("ai","sdxl")
    settings.save.reset_mock()
    for control in (
        page.use_wd,page.use_joy,page.auto_run_wd,page.auto_run_joy,
    ):
        control.setChecked(not control.isChecked())
    settings.save.assert_not_called()
    assert "ai" not in page._dirty_sections
    assert not page.ai_dirty.isVisible() and not page.save_ai_button.isEnabled() and not page.save_ai_button.isVisible()

    settings.save.reset_mock()
    page.wd_batch_size.setValue(page.wd_batch_size.value()+1)
    assert "ai" in page._dirty_sections
    assert page.ai_dirty.isVisible() and page.save_ai_button.isEnabled() and page.save_ai_button.isVisible()
    assert page.ai_dirty.text()=="Unsaved AI configuration changes"
    page.save_ai()
    assert "ai" not in page._dirty_sections


def test_setup_explains_advanced_generation_and_saves_explicit_memory_mode(setup_page):
    from PySide6.QtWidgets import QLabel

    app,page,settings=setup_page
    labels={value.text() for value in page.advanced_ai.findChildren(QLabel)}
    runtime_labels={
        value.text() for value in page.joy_benchmark_panel.findChildren(QLabel)
    }
    assert "Number of beams" in labels
    assert "Model memory mode" in runtime_labels
    assert "GPU number" in runtime_labels
    assert "Model memory mode" not in labels
    assert "GPU number" not in labels
    assert "Alternative drafts" not in labels
    assert page.joy_quantization.currentData()=="bf16"
    assert "every saved choice is preserved" in page.joy_quantization.toolTip()
    advanced_controls=(
        page.joy_quantization,page.joy_min_tokens,page.joy_beams,
        page.joy_length_penalty,page.joy_temperature,page.joy_top_k,
        page.joy_top_p,page.joy_repetition,page.joy_ngram,page.joy_gpu,
        page.joy_sample,
    )
    assert all(control.toolTip() for control in advanced_controls)
    assert all(control.accessibleDescription() for control in advanced_controls)
    assert "Temperature, Top-K, and Top-P" in page.joy_sample.toolTip()
    assert "only when varied/random wording is enabled" in page.joy_temperature.toolTip()

    settings.save.reset_mock()
    page.joy_quantization.setCurrentIndex(page.joy_quantization.findData("nf4"))
    app.processEvents()
    assert "ai" in page._dirty_sections
    summary,detail,count=page._pending_change_text()
    assert count==1
    assert "Model memory mode" in summary
    assert "4-bit model (NF4" in detail

    assert page.save_ai()
    assert settings.joycaption_quantization=="nf4"
    assert settings.joycaption_quantization_explicit is True
    settings.save.assert_called_once()


def test_setup_florence_selection_disables_joy_only_controls_and_saves(setup_page):
    from core import FLORENCE2_MODEL

    app,page,settings=setup_page
    florence_index=page.plain_language_model.findData(FLORENCE2_MODEL)
    assert florence_index>=0

    settings.save.reset_mock()
    page.plain_language_model.setCurrentIndex(florence_index)
    app.processEvents()

    assert not page.joy_prompt.isEnabled()
    assert not page.description_preset.isEnabled()
    assert not page.apply_description_preset_button.isEnabled()
    assert not page.joy_quantization.isEnabled()
    assert page.joy_quality_button.isHidden()
    assert page.joy_length_quality_button.isHidden()
    assert page.plain_language_model_note.text()=="Fast, single-pass AI Descriptions"
    assert "fixed More Detailed Caption task" in page.plain_language_model_note.toolTip()
    assert "ai" in page._dirty_sections

    assert page.save_ai()
    assert settings.plain_language_model==FLORENCE2_MODEL
    settings.save.assert_called_once()


def test_joycaption_memory_recommendation_uses_total_vram_and_preserves_choices(
    monkeypatch,
):
    from core import (
        NvidiaGpuProfile,nvidia_gpu_profile,
        recommended_joycaption_quantization,
    )
    from core import dependencies

    nvidia_gpu_profile.cache_clear()
    monkeypatch.setattr(
        dependencies.shutil,"which",lambda value:"nvidia-smi.exe"
        if value=="nvidia-smi" else None,
    )
    run=Mock(return_value=SimpleNamespace(
        stdout='0, "Fixture RTX", 16384\n',
    ))
    monkeypatch.setattr(dependencies.subprocess,"run",run)

    profile=nvidia_gpu_profile(0)

    assert profile==NvidiaGpuProfile(0,"Fixture RTX",16384)
    assert profile.total_memory_gib==16
    assert "--query-gpu=index,name,memory.total" in run.call_args.args[0]
    unset=AppSettings()
    assert recommended_joycaption_quantization(
        unset,nf4_ready=True,gpu_profile=profile,
    )=="nf4"
    assert recommended_joycaption_quantization(
        unset,nf4_ready=False,gpu_profile=profile,
    )=="bf16"
    assert recommended_joycaption_quantization(
        unset,
        nf4_ready=True,
        gpu_profile=NvidiaGpuProfile(0,"Fixture RTX",24*1024),
    )=="bf16"
    explicit=AppSettings(
        joycaption_quantization="bf16",
        joycaption_quantization_explicit=True,
    )
    assert recommended_joycaption_quantization(
        explicit,nf4_ready=True,gpu_profile=profile,
    )=="bf16"
    explicit.joycaption_quantization="nf4"
    assert recommended_joycaption_quantization(
        explicit,nf4_ready=False,gpu_profile=profile,
    )=="nf4"
    nvidia_gpu_profile.cache_clear()


def test_setup_stages_nf4_for_unset_low_vram_and_warns_before_bf16(setup_page):
    from PySide6.QtWidgets import QMessageBox
    from core import NvidiaGpuProfile

    app,page,settings=setup_page
    profile=NvidiaGpuProfile(0,"Fixture RTX",16*1024)
    with patch("qt_app.pages.nvidia_gpu_profile",return_value=profile), \
         patch.object(page,"_nf4_component_ready",return_value=False):
        page._refresh_joy_memory_recommendation()

    assert page.joy_quantization.currentData()=="bf16"
    assert "installed nothing" in page.joy_memory_guidance.text()
    assert "Set up 4-bit mode in Components" in page.joy_memory_guidance.text()

    with patch("qt_app.pages.nvidia_gpu_profile",return_value=profile), \
         patch.object(page,"_nf4_component_ready",return_value=True):
        page._refresh_joy_memory_recommendation()

    assert page.joy_quantization.currentData()=="nf4"
    assert "ai" in page._dirty_sections
    assert "16.0 GiB" in page.joy_memory_guidance.text()
    assert "recommended below 24 GiB" in page.joy_memory_guidance.text()

    bf16=page.joy_quantization.findData("bf16")
    with patch("qt_app.pages.nvidia_gpu_profile",return_value=profile), \
         patch(
             "qt_app.pages.QMessageBox.question",return_value=QMessageBox.No,
         ) as question:
        page.joy_quantization.setCurrentIndex(bf16)
        app.processEvents()

    assert page.joy_quantization.currentData()=="nf4"
    warning=question.call_args.args[2]
    assert "roughly 17 GB" in warning
    assert "24-GB-class GPU" in warning
    assert "may be substantially slower or may not fit" in warning

    with patch("qt_app.pages.nvidia_gpu_profile",return_value=profile), \
         patch(
             "qt_app.pages.QMessageBox.question",return_value=QMessageBox.Yes,
         ):
        page.joy_quantization.setCurrentIndex(bf16)
        app.processEvents()

    assert page.joy_quantization.currentData()=="bf16"
    assert page.save_ai()
    assert settings.joycaption_quantization=="bf16"
    assert settings.joycaption_quantization_explicit is True


def test_passive_guided_setup_refresh_keeps_unset_memory_recommendation_unstaged(setup_page):
    from core import NvidiaGpuProfile

    _app,page,settings=setup_page
    profile=NvidiaGpuProfile(0,"Fixture RTX",16*1024)
    assert not settings.joycaption_quantization_explicit
    assert page.joy_quantization.currentData()=="bf16"
    with patch("qt_app.pages.nvidia_gpu_profile",return_value=profile), \
         patch.object(page,"_nf4_component_ready",return_value=True):
        page.refresh_from_settings()
    assert page.joy_quantization.currentData()=="bf16"
    assert "recommended below 24 GiB" in page.joy_memory_guidance.text()
    assert "Full BF16 remains saved" in page.joy_memory_guidance.text()
    assert not page.has_unsaved_changes()
    assert page._committed_section_values["ai"]["joycaption_quantization"]=="bf16"
    assert settings.joycaption_quantization=="bf16"
    assert not settings.joycaption_quantization_explicit


def test_passive_guided_setup_refresh_preserves_pending_memory_and_prompt(setup_page):
    from core import NvidiaGpuProfile

    _app,page,settings=setup_page
    profile=NvidiaGpuProfile(0,"Fixture RTX",16*1024)
    with patch("qt_app.pages.nvidia_gpu_profile",return_value=profile), \
         patch.object(page,"_nf4_component_ready",return_value=True):
        page._refresh_joy_memory_recommendation()
        assert page.joy_quantization.currentData()=="nf4"
        page.joy_prompt.setText("A deliberately staged synthetic instruction")
        page.refresh_from_settings()
    assert page.joy_quantization.currentData()=="nf4"
    assert "This recommendation is pending" in page.joy_memory_guidance.text()
    assert page.joy_prompt.toPlainText()=="A deliberately staged synthetic instruction"
    assert "ai" in page._dirty_sections
    assert page._committed_section_values["ai"]["joycaption_quantization"]=="bf16"
    assert settings.joycaption_quantization=="bf16"
    assert not settings.joycaption_quantization_explicit


def test_ai_entry_before_inventory_stages_recommendation_after_delivery(setup_page):
    from core import NvidiaGpuProfile

    _app,page,settings=setup_page
    profile=NvidiaGpuProfile(0,"Fixture RTX",16*1024)
    page.show_section("ai","descriptions")
    assert page.joy_quantization.currentData()=="bf16"
    assert not page.has_unsaved_changes()
    with patch("qt_app.pages.nvidia_gpu_profile",return_value=profile), \
         patch.object(page,"_nf4_component_ready",return_value=True):
        page._component_inventory_complete((DependencyService(settings),profile,False))
    assert page.joy_quantization.currentData()=="nf4"
    assert "ai" in page._dirty_sections
    assert page._committed_section_values["ai"]["joycaption_quantization"]=="bf16"
    assert settings.joycaption_quantization=="bf16"


def test_unrelated_setup_preferences_do_not_restart_content_safety(setup_page):
    _app,page,_settings=setup_page
    changed=Mock(); page.content_level_changed.connect(changed)

    page.restore_last.setChecked(not page.restore_last.isChecked())

    changed.assert_not_called()


def test_setup_hands_scan_policies_to_automation(setup_page):
    app,page,settings=setup_page
    opened=Mock(); page.open_automation.connect(opened)
    page.show_section("general","scanning"); app.processEvents()

    assert page.open_evidence_intake_button.isVisible()
    assert page.open_scan_scope_policy_button.isVisible()
    assert not page.auto_import_source.isVisible()
    page.open_scan_scope_policy_button.click(); app.processEvents()
    opened.assert_called_once_with("automation.library_checks.scope",None)
    opened.reset_mock()
    page.open_evidence_intake_button.click(); app.processEvents()
    opened.assert_called_once_with("automation.evidence.intake",None)

    settings.auto_import_source_evidence=False
    prior_scope=settings.include_subfolders
    prior_startup=settings.validate_library_on_startup
    page.sync_evidence_intake()
    settings.save.reset_mock()
    page.restore_last.setChecked(not page.restore_last.isChecked())
    app.processEvents()
    settings.save.assert_called_once()
    assert settings.auto_import_source_evidence is False
    assert settings.include_subfolders is prior_scope
    assert settings.validate_library_on_startup is prior_startup

    opened.reset_mock()
    page.show_section("general","startup"); app.processEvents()
    assert not page.open_startup_library_check_policy_button.isVisible()
    opened.assert_not_called()


def test_confirmed_rating_tags_drive_gallery_safety_without_vocabulary_records(tmp_path):
    annotation=ImageAnnotation(image=str(tmp_path/"sample.png")); annotation.sdxl_tags=["explicit"]
    knowledge=Mock(); knowledge.find.return_value=None

    assert effective_rating(annotation,knowledge)=="explicit"


def test_gallery_content_safety_is_fail_safe_and_nonblocking(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication,QGraphicsBlurEffect
    from qt_app.content_safety import GalleryContentSafetyPolicy
    from qt_app.gallery import ImageCard,filter_content_paths,set_content_safety_policy
    import qt_app.gallery as gallery_module

    app=QApplication.instance() or QApplication([])
    image=tmp_path/"sample.png"; image.write_bytes(b"image")
    settings=AppSettings(gallery_content_level="sensitive",gallery_hidden_ratings=["explicit"])
    knowledge=Mock(); knowledge.tags={}; knowledge.find.return_value=None
    policy=GalleryContentSafetyPolicy(settings,knowledge)
    original=gallery_module._content_safety_policy; set_content_safety_policy(policy)
    try:
        # A gallery pass must never perform a sidecar read. Rating preferences
        # keep every image in paging and blur protected unknown previews until
        # the owning background worker classifies them.
        policy.rating_for=Mock(side_effect=AssertionError("blocking classifier called from gallery"))
        paths=[tmp_path/f"image-{index}.png" for index in range(10_000)]
        started=perf_counter(); visible,hidden=filter_content_paths(paths); elapsed=perf_counter()-started
        assert visible==paths and hidden==0 and elapsed<0.75
        policy.rating_for.assert_not_called()

        card=ImageCard(image); policy(image,card); app.processEvents()
        assert card._content_blurred is True
        assert isinstance(card.preview.graphicsEffect(),QGraphicsBlurEffect)
        policy.rating_for.assert_not_called()

        policy._latest[str(image)]="explicit"
        policy(image,card); app.processEvents()
        assert card._content_rating=="explicit" and card._content_blurred is True
        assert isinstance(card.preview.graphicsEffect(),QGraphicsBlurEffect)
        settings.gallery_content_level="explicit"
        policy(image,card); app.processEvents()
        assert card._content_blurred is True
        assert isinstance(card.preview.graphicsEffect(),QGraphicsBlurEffect)
        settings.gallery_hidden_ratings=[]
        policy(image,card); app.processEvents()
        assert card._content_blurred is False and card.preview.graphicsEffect() is None
        policy._latest[str(image)]="unknown"; policy._basis[str(image)]="No dependable rating yet"
        policy(image,card); app.processEvents()
        assert card._content_rating=="unknown" and card._content_blurred is True
        assert "no dependable content rating yet" in card.accessibleName()
        policy._latest[str(image)]="explicit"; policy._pending_validation.add(str(image))
        policy.mark_unavailable((image,),"Content-rating evidence could not be checked"); policy(image,card); app.processEvents()
        assert policy.cached_rating(image)=="unknown" and str(image) not in policy._pending_validation
        assert card._content_rating=="unknown" and "could not be checked" in policy.cached_basis(image)
    finally:
        set_content_safety_policy(original)
        card.close() if "card" in locals() else None


def test_gallery_card_shows_saved_coverage_independently_of_ai_history(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from core.image_workflow_state import ImageKnowledgeCoverage
    from qt_app.gallery import ImageCard

    app=QApplication.instance() or QApplication([])
    for width in (112,136,180,264):
        card=ImageCard(tmp_path/"synthetic.png",card_width=width); card.show()
        try:
            card.set_ai_scan_history("2026-09-08T10:00:00+00:00", "2026-09-08T11:00:00+00:00")
            assert card.knowledge_badge.coverage.tags is None
            assert card.knowledge_badge.coverage.descriptions is None
            assert "2026-09-08" in card.knowledge_badge.toolTip()
            coverage=ImageKnowledgeCoverage(True,False,"Tags: coverage looks complete.","Descriptions: thin coverage.")
            card.set_knowledge_coverage(coverage)
            card.set_ai_scan_history("", "")
            app.processEvents()
            assert card.knowledge_badge.coverage == coverage
            assert "no recorded completed run" in card.knowledge_badge.toolTip()
            assert "Tags: coverage looks complete" in card.accessibleName()
            assert card.knowledge_badge.width()==card.knowledge_badge.height()==40
            assert card.knowledge_badge.width()<=card.preview_layer.width()
            assert card.knowledge_badge.height()<=card.preview_layer.height()
            card.set_ai_scan_history()
            assert "history not loaded" in card.knowledge_badge.toolTip()
            assert "no recorded completed run" not in card.knowledge_badge.toolTip()
            assert card.knowledge_badge.coverage == coverage
            card.set_knowledge_coverage()
            assert card.knowledge_badge.coverage.tags is None
        finally:
            card.close(); app.processEvents()

def test_gallery_card_ai_scan_age_is_compact_and_always_relative():
    from datetime import datetime,timedelta,timezone
    from qt_app.gallery import ImageCard

    now=datetime(2026,7,29,18,0,tzinfo=timezone.utc)
    assert ImageCard._format_ai_scan_age(now.isoformat(),now)=="<1m ago"
    assert ImageCard._format_ai_scan_age((now-timedelta(minutes=9)).isoformat(),now)=="9m ago"
    assert ImageCard._format_ai_scan_age((now-timedelta(hours=14)).isoformat(),now)=="14h ago"
    assert ImageCard._format_ai_scan_age((now-timedelta(days=3)).isoformat(),now)=="3d ago"
    assert ImageCard._format_ai_scan_age((now-timedelta(days=15)).isoformat(),now)=="2w ago"
    assert ImageCard._format_ai_scan_age((now-timedelta(days=90)).isoformat(),now)=="3mo ago"
    assert ImageCard._format_ai_scan_age((now-timedelta(days=800)).isoformat(),now)=="2y ago"
    assert ImageCard._format_ai_scan_age((now+timedelta(minutes=2)).isoformat(),now)=="<1m ago"
    assert ImageCard._format_ai_scan_age("not-a-time",now)=="time unavailable"


def test_ai_history_does_not_claim_not_run_for_legacy_durable_evidence():
    from core import AIEvidence,ImageWorkflowStateService

    record=SimpleNamespace(annotation=SimpleNamespace(
        source={},
        ai_evidence=[
            AIEvidence(kind="sdxl_tags",tags=[{"tag":"blue hair"}]),
            AIEvidence(
                kind="plain_language",
                plain_language="A character with blue hair.",
            ),
        ],
    ))

    assert ImageWorkflowStateService._latest_ai_scan_times(record)==(
        "time unavailable","time unavailable",
    )


def test_dataset_quick_review_suppresses_image_ignored_findings(
    monkeypatch,tmp_path,
):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication,QLabel,QPushButton,QTreeWidget
    from core import AIEvidence,ImageRecord,TagDatabase
    from qt_app.dataset_page import DatasetPage

    app=QApplication.instance() or QApplication([])
    image=tmp_path/"ignored-findings.png"; image.write_bytes(b"image")
    record=ImageRecord(image)
    record.annotation.source.update({
        "rejected_tags":["blue hair","furry"],
        "rejected_descriptions":["The character has blue hair."],
        "candidate_findings":[
            {"kind":"tag","value":"blue hair","sources":["TXT caption"]},
            {"kind":"tag","value":"furry","sources":["Image metadata"]},
            {
                "kind":"description","value":"The character has blue hair.",
                "sources":["TXT caption"],
            },
            {"kind":"tag","value":"cat ears","sources":["TXT caption"]},
        ],
    })
    record.annotation.ai_evidence=[AIEvidence(
        id="ai-tags",kind="sdxl_tags",model_id="test model",
        tags=[{"tag":"blue hair"},{"tag":"cat ears"}],
    )]
    page=SimpleNamespace(
        quick_review_items=QTreeWidget(),quick_review_status=QLabel(),
        quick_review_open=QPushButton(),
        state=SimpleNamespace(knowledge=TagDatabase(tmp_path/"tags.json")),
        settings=SimpleNamespace(ignored_plain_language_sentences=[]),
        _set_quick_review_count=Mock(),
    )

    DatasetPage._populate_quick_review(page,record)
    app.processEvents()

    assert page.quick_review_items.topLevelItemCount()==1
    assert page.quick_review_items.topLevelItem(0).text(0)=="cat ears"
    assert page.quick_review_status.text()=="1 finding ready for review."
    assert page.quick_review_open.isEnabled()
    page._set_quick_review_count.assert_called_once_with(1)


def test_ingest_ready_summary_explains_confirmed_coverage_without_requiring_ai(tmp_path):
    from qt_app.ingest_page import IngestPage

    image=tmp_path/"ready.png"
    annotation=SimpleNamespace(
        all_structured_tags=lambda:["solo"],
        sdxl_tags=["solo"],
        plain_language=["A cat sits beside a sunny window."],
        ai_evidence=[],
    )
    record=SimpleNamespace(
        image_path=image,
        sidecar_path=image.with_suffix(".tags.json"),
        annotation=annotation,
    )
    workflow=SimpleNamespace(
        ready=True,
        last_sdxl_ai_scan="2026-07-29T10:00:00+00:00",
        last_plain_language_ai_scan="",
    )
    page=SimpleNamespace(
        found=Mock(),rows=[],current_record=record,
        current_report=SimpleNamespace(tag_sources=lambda:{},sources=[]),
        update_summary=Mock(),populate_inline_suggestions=Mock(return_value=0),
        workflow_states=SimpleNamespace(assess=Mock(return_value=workflow)),
        recommendation=Mock(),recommended_button=Mock(),recommended_action="",
        readiness_details=Mock(),readiness_details_toggle=Mock(),
    )

    IngestPage.populate_found(page)

    summary=page.recommendation.setText.call_args.args[0]
    assert "Image Knowledge complete" in summary
    assert "Choose Move to… to continue" in summary
    assert "Mark Reviewed" not in summary
    assert "AI scan coverage" not in summary
    details=page.readiness_details.setText.call_args.args[0]
    assert "no blocking Image Knowledge issue was found" in details
    assert "AI Tags — completed" in details
    assert "AI Descriptions — no completed run" in details
    page.readiness_details_toggle.setChecked.assert_called_with(False)
    page.readiness_details_toggle.setVisible.assert_called_with(True)
    assert page.summary_action==""
    assert page.recommended_action==""
    page.recommended_button.hide.assert_called_once()


def test_ingest_hides_empty_quick_review_and_returns_to_summary(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication,QTabWidget,QWidget
    from qt_app.ingest_page import IngestPage

    app=QApplication.instance() or QApplication([])
    tabs=QTabWidget(); summary=QWidget(); quick=QWidget()
    tabs.addTab(summary,"Summary"); tabs.addTab(quick,"Quick Review")
    page=SimpleNamespace(
        inspect_tabs=tabs,next_step_tab=summary,quick_review_tab=quick,
    )

    IngestPage._set_quick_review_count(page,3)
    tabs.setCurrentWidget(quick)
    assert tabs.isTabVisible(1)
    assert tabs.tabText(1)=="Quick Review (3)"

    IngestPage._set_quick_review_count(page,0)
    app.processEvents()

    assert not tabs.isTabVisible(1)
    assert tabs.currentWidget() is summary
    assert tabs.tabText(1)=="Quick Review"


def test_ingest_complete_unreviewed_record_has_no_manual_readiness_gate(tmp_path):
    from qt_app.ingest_page import IngestPage

    image=tmp_path/"review-only.png"
    annotation=SimpleNamespace(
        all_structured_tags=lambda:["general","solo"],
        sdxl_tags=["general","solo"],plain_language=["A person stands outside."],
        ai_evidence=[],review_status="needs_review",
    )
    record=SimpleNamespace(
        image_path=image,sidecar_path=image.with_suffix(".tags.json"),
        annotation=annotation,
    )
    workflow=SimpleNamespace(
        ready=True,key="reviewed",label="Image Knowledge complete",detail="",
        score=100,last_sdxl_ai_scan="current",last_plain_language_ai_scan="current",
        score_components=(
            SimpleNamespace(key="authoritative_record",score=70,maximum=70),
            SimpleNamespace(key="review_resolution",score=30,maximum=30),
        ),
        score_issues=(),next_image_knowledge_action="",
        training_export_health_label="Current and Verified",
        training_export_profile_id="collectigen.sdxl.tags-and-descriptions",
    )
    page=SimpleNamespace(
        found=Mock(),rows=[],current_record=record,
        current_report=SimpleNamespace(tag_sources=lambda:{},sources=[]),
        update_summary=Mock(),populate_inline_suggestions=Mock(return_value=0),
        workflow_states=SimpleNamespace(assess=Mock(return_value=workflow)),
        recommendation=Mock(),recommended_button=Mock(),recommended_action="",
        summary_action_button=Mock(),summary_action="",
        summary_edit_button=Mock(),
        readiness_details=Mock(),readiness_details_toggle=Mock(),
    )

    IngestPage.populate_found(page)

    summary=page.recommendation.setText.call_args.args[0]
    assert "Image Knowledge complete" in summary
    details=page.readiness_details.setText.call_args.args[0]
    assert "can be included in Move to Library" in details
    assert "Mark Reviewed" not in details
    assert page.summary_action==""
    page.summary_action_button.setVisible.assert_called_with(False)
    page.summary_edit_button.show.assert_called_once_with()

    page.current_record.annotation.review_status="reviewed"
    page.summary_edit_button.reset_mock()
    IngestPage.populate_found(page)
    assert page.summary_action==""
    page.summary_action_button.setVisible.assert_called_with(False)
    page.summary_edit_button.show.assert_called_once_with()

    page.current_record.annotation.plain_language=[]
    page.summary_edit_button.reset_mock()
    IngestPage.populate_found(page)
    assert page.summary_action=="editor"
    page.summary_action_button.setText.assert_called_with("Add Description…")
    page.summary_edit_button.show.assert_not_called()


def test_ingest_complete_next_step_tracks_inspected_image_selection():
    from pathlib import Path
    from types import SimpleNamespace
    from unittest.mock import Mock
    from qt_app.ingest_page import IngestPage

    inspected=Path("synthetic-inspected.png")
    other=Path("synthetic-other.png")
    page=SimpleNamespace(
        _complete_inspected_image=True,current_path=inspected,
        selected=set(),recommendation=Mock(),
    )
    IngestPage._sync_complete_move_recommendation(page)
    assert "Select this image's card" in page.recommendation.setText.call_args.args[0]

    page.selected.add(other)
    IngestPage._sync_complete_move_recommendation(page)
    assert "not selected" in page.recommendation.setText.call_args.args[0]

    page.selected.add(inspected)
    IngestPage._sync_complete_move_recommendation(page)
    assert "Choose Move to…" in page.recommendation.setText.call_args.args[0]


def test_ingest_findings_route_to_editor_without_quick_accepting(tmp_path):
    from qt_app.ingest_page import IngestPage

    image=tmp_path/"pending.png"
    annotation=SimpleNamespace(
        all_structured_tags=lambda:[],
        sdxl_tags=[],plain_language=[],ai_evidence=[],source={},
    )
    record=SimpleNamespace(
        image_path=image,
        sidecar_path=image.with_suffix(".tags.json"),
        annotation=annotation,
    )
    page=SimpleNamespace(
        found=Mock(),rows=[],current_record=record,
        current_report=SimpleNamespace(tag_sources=lambda:{},sources=[]),
        update_summary=Mock(),populate_inline_suggestions=Mock(return_value=3),
        workflow_states=Mock(),recommendation=Mock(),
        recommended_button=Mock(),recommended_action="",
        open_data_editor=Mock(),
    )

    IngestPage.populate_found(page)

    assert page.recommended_action=="editor"
    page.recommended_button.setText.assert_called_once_with(
        "Review Findings (3)"
    )
    assert annotation.sdxl_tags==[]
    assert annotation.plain_language==[]

    IngestPage.add_inline_suggestions(page)
    page.open_data_editor.assert_called_once_with()


def test_lowercase_metadata_prose_stays_nonactionable_in_editor_and_ingest(
    monkeypatch,tmp_path,
):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication,QLabel,QTreeWidget
    from core import CharacterDatabase,ImageRecord,TagDatabase
    from core.metadata_sync import MetadataSyncService
    from core.source_inspection import EvidenceSource,ImageEvidenceReport
    import qt_app.image_data_editor as editor_module
    from qt_app.ingest_page import IngestPage

    sentence="her tail is white and fluffy"
    parsed=MetadataSyncService._parse_embedded_item({"Subject":sentence})
    image=tmp_path/"lowercase-metadata-prose.png"; image.write_bytes(b"image")
    record=ImageRecord(image)
    record.annotation.plain_language=["Her tail is white and fluffy."]
    record.annotation.source["candidate_findings"]=[{
        "kind":"tag","value":sentence,"sources":["Image metadata"],
    }]
    metadata_source=EvidenceSource(
        "Image metadata",available=True,
        ambiguous_fragments=parsed["ambiguous_fragments"],
        type_issues=parsed["type_issues"],
        tag_fields=parsed["tag_fields"],
    )
    report=ImageEvidenceReport(image,[metadata_source])
    knowledge=TagDatabase(tmp_path/"tags.json")
    characters=CharacterDatabase(tmp_path/"characters"); characters.load()
    monkeypatch.setattr(
        editor_module,"CATEGORIES_PATH",tmp_path/"categories.json",
    )
    app=QApplication.instance() or QApplication([])
    editor=editor_module.ImageDataEditor(
        record,report,knowledge=knowledge,characters=characters,
        allow_ai=False,image_knowledge_only=True,
    )
    editor.show(); app.processEvents()
    try:
        assert not editor.pending_tag_chips._chips
        assert editor.description_suggestions.topLevelItemCount()==0
        assert (
            f"Image metadata ambiguous (not imported): {sentence}"
            in editor.sources.toPlainText()
        )
        assert "Image metadata type warning:" in editor.sources.toPlainText()
        assert sentence in editor.raw_sources.toPlainText()

        page=SimpleNamespace(
            inline_suggestions=QTreeWidget(),additional_label=QLabel(),
            current_record=record,current_report=report,
            state=SimpleNamespace(knowledge=knowledge),
            settings=SimpleNamespace(ignored_plain_language_sentences=[]),
        )
        assert IngestPage.populate_inline_suggestions(page)==0
        assert page._pending_imports==[]
        assert page.inline_suggestions.topLevelItemCount()==0
    finally:
        editor.close(); app.processEvents()


def test_unresolved_template_is_explained_but_not_actionable_in_editor(
    monkeypatch,tmp_path,
):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from core import CharacterDatabase,ImageRecord,TagDatabase
    import qt_app.image_data_editor as editor_module

    value="{color} thighhighs"
    image=tmp_path/"template-evidence.png"; image.write_bytes(b"image")
    record=ImageRecord(image)
    record.annotation.source["candidate_findings"]=[{
        "kind":"ambiguous","value":value,"sources":["TXT caption"],
        "reason":"The source contains an unresolved Automation template, not a concrete SDXL Tag.",
    }]
    knowledge=TagDatabase(tmp_path/"tags.json")
    characters=CharacterDatabase(tmp_path/"characters"); characters.load()
    monkeypatch.setattr(
        editor_module,"CATEGORIES_PATH",tmp_path/"categories.json",
    )
    app=QApplication.instance() or QApplication([])
    editor=editor_module.ImageDataEditor(
        record,knowledge=knowledge,characters=characters,
        allow_ai=False,image_knowledge_only=True,
    )
    editor.show(); app.processEvents()
    try:
        assert not editor.pending_tag_chips._chips
        detail=editor.sources.toPlainText()
        assert f"from TXT caption (not imported): {value}" in detail
        assert "unresolved Automation template" in detail
    finally:
        editor.close(); app.processEvents()


def test_ingest_identity_preparation_restores_removed_tag_before_image_save(
    monkeypatch,tmp_path,
):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication,QWidget
    from core import ImageRecord,TagDatabase
    import qt_app.ingest_page as ingest_module
    import qt_app.tag_identity_review as review_module

    app=QApplication.instance() or QApplication([])
    knowledge=TagDatabase(tmp_path/"tags.json")
    knowledge.removed_tag_ids.add("amity_blight")
    knowledge._rebuild_lookup()
    image=tmp_path/"ingest.png"; image.write_bytes(b"synthetic")
    record=ImageRecord(image)
    record.annotation.sdxl_tags=["amity blight"]
    page=QWidget(); page.state=SimpleNamespace(knowledge=knowledge)
    monkeypatch.setattr(
        review_module,"confirm_removed_identity_restoration",
        lambda *_args,**_kwargs:True,
    )
    try:
        assert ingest_module.IngestPage._prepare_confirmed_identities(page,record)
        assert knowledge.find("amity blight").id=="amity_blight"
        assert record.annotation.tag_identities["amity blight"]=="amity_blight"
        assert not record.sidecar_path.exists()
    finally:
        page.close(); app.processEvents()


def test_setup_explains_rating_range_and_always_blur_override(setup_page):
    _app,page,_settings=setup_page

    assert page.apply_blur_label.text()=="Always blur (overrides the range)"
    assert "Effective preview protection" in page.content_safety_note.text()
    page.hidden_ratings["explicit"].setChecked(True)
    assert "Always-blur overrides" in page.content_safety_note.text()
    assert "intentionally revealed" in page.content_safety_note.text()


def test_dataset_default_open_skips_complete_search_index_load(tmp_path):
    from qt_app.dataset_page import DatasetPage

    index=Mock(_records_revision=0); image=tmp_path/"sample.png"
    fake=SimpleNamespace(
        dataset=SimpleNamespace(root=tmp_path,images=[image],index=index),
        state_filter=SimpleNamespace(currentData=lambda:"all"),
        projection_filter=SimpleNamespace(currentData=lambda:"all"),
        record_filter=SimpleNamespace(currentIndex=lambda:0),
        caption_filter=SimpleNamespace(currentIndex=lambda:0),
        search=SimpleNamespace(text=lambda:""),batch_selected=set(),page=3,filtered=[],render_page=Mock(),
    )

    DatasetPage.apply_filters(fake)

    index.records_by_path.assert_not_called()
    assert fake.filtered==[image] and fake.page==0


def test_dataset_filters_name_distinct_image_knowledge_and_training_txt_states(
    monkeypatch,
):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from qt_app.dataset_page import DatasetPage,_labeled_filter

    app=QApplication.instance() or QApplication([])
    state_group,state_label,state_filter=_labeled_filter(
        "Image Knowledge",
        (("All image data","all"),("Images with Problems","problem")),
        "Image Knowledge status filter",
        "Current working-library status",
    )
    projection_group,projection_label,projection_filter=_labeled_filter(
        "Training TXT",
        (("All TXT projections","all"),("TXT needs synchronization","needs_sync")),
        "Training TXT projection filter",
        "Separate output status",
    )
    try:
        assert state_label.text()=="Image Knowledge"
        assert state_label.buddy() is state_filter
        assert state_filter.accessibleName()=="Image Knowledge status filter"
        assert state_filter.itemData(1)=="problem"
        assert state_filter.itemText(1)=="Images with Problems"
        assert projection_label.text()=="Training TXT"
        assert projection_label.buddy() is projection_filter
        assert projection_filter.accessibleName()=="Training TXT projection filter"
        assert projection_filter.itemData(1)=="needs_sync"
        assert not hasattr(DatasetPage,"find_attention")
    finally:
        state_group.close(); projection_group.close(); app.processEvents()


def test_dataset_stage_filters_are_specific_to_the_current_workflow():
    from qt_app.dataset_page import DatasetPage

    assert DatasetPage._stage_filter_options("unprepared")==(
        ("All unprepared images","all"),
    )
    assert DatasetPage._stage_filter_options("complete")==(
        ("All complete images","all"),
    )
    partial=dict(DatasetPage._stage_filter_options("partial"))
    assert partial=={
        "All partially prepared":"all",
        "Image Knowledge incomplete":"incomplete",
        "AI findings to review":"ai",
        "Needs fact review":"review",
        "Images with Problems":"problem",
    }


def test_dataset_workflow_cache_write_failure_keeps_in_memory_state(tmp_path):
    from qt_app.dataset_page import DatasetPage

    image=tmp_path/"image.png"
    class FailingIndex:
        record_workflow_states=Mock(
            side_effect=sqlite3.OperationalError("cache unavailable")
        )
    index=FailingIndex()
    page=SimpleNamespace(
        _readiness_context_fingerprint="context-a",
        workflow_states=SimpleNamespace(context_fingerprint=lambda:"context-a"),
        dataset=SimpleNamespace(
            manager_for_path=lambda _path:SimpleNamespace(index=index),
        ),
    )
    workflow=SimpleNamespace(to_cache_dict=lambda:{"version":1})

    persisted=DatasetPage._persist_workflow_states(
        page,{image:((None,None),workflow)},
    )

    assert persisted is False


def test_dataset_knowledge_refresh_invalidates_derived_workflow_context(monkeypatch):
    import qt_app.dataset_page as dataset_module

    engine=SimpleNamespace(rules=[])
    monkeypatch.setattr(
        dataset_module.ConflictRuleEngine,"load",lambda *_args,**_kwargs:engine,
    )
    workflow=SimpleNamespace(
        knowledge=None,categories=None,characters=None,
        context_fingerprint=lambda:"context-new",
    )
    page=SimpleNamespace(
        state=SimpleNamespace(knowledge=object()),workflow_states=workflow,
        categories=object(),characters=object(),
        _readiness_context_fingerprint="context-old",
        _readiness_cache={Path("cached.png"):object()},
        _inspection_detail_cache={("cached",):object()},
        _invalidate_workflow_work=Mock(),_invalidate_editor_load=Mock(),
        _restore_persisted_workflow_states=Mock(),
        training_caption_projection=None,image_identity_correction=None,
        _defer_expensive_initialization=False,
        conflict_rule=Mock(),current_record=None,current_path=None,
        apply_filters=Mock(),
    )
    page.conflict_rule.currentData.return_value=""
    page.conflict_rule.findData.return_value=-1

    dataset_module.DatasetPage.refresh_system_knowledge(page)

    page._invalidate_workflow_work.assert_called_once_with()
    page._invalidate_editor_load.assert_called_once_with()
    page._restore_persisted_workflow_states.assert_called_once_with()
    assert page._readiness_context_fingerprint=="context-new"
    assert page._readiness_cache=={} and page._inspection_detail_cache=={}
    page.apply_filters.assert_called_once_with(preserve_page=True)


def test_dataset_background_card_status_refresh_preserves_current_results(tmp_path):
    from qt_app.dataset_page import DatasetPage

    image=tmp_path/"sample.png"; cached=((),SimpleNamespace(key="reviewed"))
    fake=SimpleNamespace(
        _filter_state_automatic=True,_filter_state_task=object(),_filter_generation=4,
        _readiness_cache={},state=SimpleNamespace(finish_long_operation=Mock()),
        cancel_projection_button=Mock(),header=Mock(),render_page=Mock(),apply_filters=Mock(),
        cards={str(image):Mock()},_configure_gallery_card=Mock(),
        _notify_background_work_finished=Mock(),
    )

    owner=fake._filter_state_task
    DatasetPage._workflow_filter_complete(
        fake,owner,(4,{image:cached},False,False,()),
    )

    assert fake._readiness_cache[image]==cached
    fake._configure_gallery_card.assert_called_once_with(image,fake.cards[str(image)])
    fake.render_page.assert_not_called()
    fake.apply_filters.assert_called_once_with(preserve_page=True)
    fake._notify_background_work_finished.assert_called_once_with()


def test_dataset_edit_refresh_keeps_status_inside_active_selection(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication,QDialog
    from core import EventBus
    from qt_app.dataset_page import DatasetPage
    from qt_app.gallery import ImageCard

    app=QApplication.instance() or QApplication([])
    image=tmp_path/"sample.png"; image.write_bytes(b"image")
    card=ImageCard(image); card.set_visual_status("yellow","Needs review"); card.set_active_selected(True)
    workflow=SimpleNamespace(color="green",detail="No blocking issue",label="Image Knowledge complete",score=82)
    events=EventBus(); published=[]
    events.subscribe("image_data_changed",lambda **payload:published.append(payload))
    page=SimpleNamespace(
        workflow_states=SimpleNamespace(assess=Mock(return_value=workflow)),
        _readiness_cache={},cards={str(image):card},audit_issues={},attention_results={},
        _workflow_signatures=lambda _path:(None,None),
        current_record=None,undo_annotation=None,settings=Mock(),characters=Mock(),
        dataset=SimpleNamespace(index=object()),_cache_record=Mock(),
        state=SimpleNamespace(knowledge=Mock(),events=events),run_image_ai=Mock(),_active_editor=None,
        _invalidate_inspection_cache=Mock(),undo_button=Mock(),inspect_image=Mock(),
    )
    page._configure_gallery_card=lambda path,value:DatasetPage._configure_gallery_card(page,path,value)
    page._refresh_cached_workflow_state=lambda path:DatasetPage._refresh_cached_workflow_state(page,path,workflow=workflow)
    page._publish_editor_image_data_changed=lambda path,**kwargs:DatasetPage._publish_editor_image_data_changed(page,path,**kwargs)
    dialog=SimpleNamespace(
        ai_requested=SimpleNamespace(connect=Mock()),exec=Mock(return_value=QDialog.Accepted),
        persisted_changes=True,
    )
    monkeypatch.setattr("qt_app.dataset_page.ImageDataEditor",lambda *_args,**_kwargs:dialog)
    record=SimpleNamespace(image_path=image,annotation=SimpleNamespace())

    DatasetPage._run_data_editor_dialog(page,record,None); app.processEvents()

    assert page._readiness_cache[image][1] is workflow
    assert card.property("selected") is True and card.visual_status=="green"
    assert card.status_frame.property("visualStatus")=="green"
    page.inspect_image.assert_called_once_with(str(image),record)
    assert published==[{
        "image":str(image),"source":"universal_editor",
        "evidence_changed":True,
    }]
    card.close()


def test_gallery_accessibility_keeps_conflict_detail_and_active_selection(tmp_path):
    from PySide6.QtWidgets import QApplication
    from qt_app.gallery import ImageCard

    app=QApplication.instance() or QApplication([])
    image=tmp_path/"conflict.png"; image.write_bytes(b"synthetic")
    card=ImageCard(image)
    detail=(
        "Conflicting hair lengths on one character: short hair, absurdly long hair. "
        "Choose the correct tag or mark this image as a valid exception."
    )
    try:
        card.set_visual_status("yellow",detail)
        card.set_active_selected(True)

        assert "Uncertain" in card.accessibleName()
        assert detail in card.accessibleName()
        assert "active image" in card.accessibleName()
        assert card.visual_status=="yellow"
        assert card.status_frame.property("visualStatus")=="yellow"
        assert card.property("selected") is True
    finally:
        card.close(); app.processEvents()


def test_gallery_duplicate_badge_distinguishes_exact_and_visual_evidence(tmp_path):
    from PySide6.QtWidgets import QApplication
    from qt_app.gallery import ImageCard

    app=QApplication.instance() or QApplication([])
    image=tmp_path/"candidate.png"; image.write_bytes(b"synthetic")
    card=ImageCard(image)
    try:
        card.set_duplicate_candidate(
            "exact",match_count=2,scope_label="Ingest versus Dataset",
            exact_relations=1,visual_relations=1,
        )
        badge=card.duplicate_candidate_badge
        assert not badge.isHidden() and badge.kind=="exact"
        assert badge.accessibleName()=="Possible exact duplicate"
        assert "Rendering this badge does not scan" in badge.toolTip()
        assert "Ingest versus Dataset" in badge.toolTip()

        card.set_duplicate_candidate(
            "similar",match_count=1,visual_relations=1,truncated=True,
        )
        assert badge.kind=="similar"
        assert badge.accessibleName()=="Visually similar candidate"
        assert "safety bound" in badge.toolTip()

        card.set_duplicate_candidate()
        assert badge.isHidden()
    finally:
        card.close(); app.processEvents()


def test_dataset_selection_queues_record_read_instead_of_blocking(monkeypatch,tmp_path):
    from qt_app.dataset_page import DatasetPage

    completed=Mock(); failed=Mock(); task=SimpleNamespace(
        signals=SimpleNamespace(complete=SimpleNamespace(connect=completed),failed=SimpleNamespace(connect=failed)),
    )
    fake=SimpleNamespace(
        current_path=None,inspector=Mock(),image_name=Mock(),cards={},tabs=Mock(),overview=Mock(),
        training_preview=Mock(),issue_details=Mock(),_record_inspection_generation=0,
        _record_inspection_task=None,pool=SimpleNamespace(start=Mock()),update_responsive_layout=Mock(),
        _record_inspection_loaded=Mock(),_record_inspection_failed=Mock(),
        _cancel_transient_inspection=Mock(),_queue_responsive_layout=Mock(),
    )
    monkeypatch.setattr("qt_app.dataset_page.QTimer.singleShot",lambda *_:None)
    monkeypatch.setattr("qt_app.dataset_page.AsyncCallTask",lambda callback:task)
    image_record=Mock(side_effect=AssertionError("record read happened before background task"))
    monkeypatch.setattr("qt_app.dataset_page.ImageRecord",image_record)

    DatasetPage.inspect_image(fake,str(tmp_path/"sample.png"))

    image_record.assert_not_called(); fake.pool.start.assert_called_once_with(task,1)
    fake.overview.setPlainText.assert_called_with("Loading this image's information in the background…")
    fake.tabs.setCurrentWidget.assert_not_called()


def test_dataset_inspection_cancels_superseded_tasks_before_replacement():
    from qt_app.dataset_page import DatasetPage

    record_task=Mock(); details_task=Mock()
    pool=SimpleNamespace(tryTake=Mock(return_value=True))
    dataset=SimpleNamespace(
        pool=pool,_record_inspection_task=record_task,_inspection_task=details_task,
    )

    DatasetPage._cancel_transient_inspection(dataset,"_record_inspection_task")
    DatasetPage._cancel_transient_inspection(dataset,"_inspection_task")

    record_task.cancel.assert_called_once_with()
    details_task.cancel.assert_called_once_with()
    assert [item.args[0] for item in pool.tryTake.call_args_list]==[
        record_task,details_task,
    ]
    assert dataset._record_inspection_task is None
    assert dataset._inspection_task is None


def test_dataset_stale_inspection_result_cannot_replace_active_path(tmp_path):
    from qt_app.dataset_page import DatasetPage

    active=tmp_path/"active.png"; stale=tmp_path/"stale.png"
    current_task=SimpleNamespace(state="running")
    dataset=SimpleNamespace(
        _inspection_detail_cache={},_inspection_generation=2,current_path=active,
        _inspection_task=current_task,_inspection_details_path=None,_inspection_error="",
        training_preview=Mock(),issue_details=Mock(),
    )

    DatasetPage._training_details_ready(
        dataset,("stale preview","stale issues",[]),str(stale),1,("stale",),
    )

    assert dataset._inspection_task is current_task
    assert dataset._inspection_details_path is None
    assert dataset._inspection_error==""
    dataset.training_preview.setPlainText.assert_not_called()
    dataset.issue_details.setPlainText.assert_not_called()


def test_dataset_inspection_diagnostics_distinguish_running_failure_and_success(tmp_path):
    from qt_app.dataset_page import DatasetPage

    active=tmp_path/"active.png"
    task=SimpleNamespace(state="running")
    pool=SimpleNamespace(activeThreadCount=lambda:2,maxThreadCount=lambda:8)
    dataset=SimpleNamespace(
        current_path=active,_record_inspection_task=None,_record_inspection_error="",
        _inspection_generation=3,_inspection_task=task,
        _inspection_details_path=None,_inspection_error="",
        pool=pool,training_preview=Mock(),issue_details=Mock(),
        _inspection_detail_cache={},
    )

    assert DatasetPage.inspection_background_state(dataset)=={
        "state":"details_running","path":str(active),"details_path":"",
        "record_task":"idle","details_task":"running","error":"",
        "pool_active":2,"pool_limit":8,
    }

    DatasetPage._training_details_failed(dataset,str(active),3,"controlled failure")
    failed=DatasetPage.inspection_background_state(dataset)
    assert failed["state"]=="failed"
    assert failed["error"]=="controlled failure"

    dataset._inspection_error=""
    DatasetPage._training_details_ready(
        dataset,("ready preview","ready issues",[]),str(active),3,("active",),
    )
    ready=DatasetPage.inspection_background_state(dataset)
    assert ready["state"]=="ready"
    assert ready["details_path"]==str(active)


def test_dataset_double_click_queues_editor_and_preview_load(monkeypatch,tmp_path):
    from qt_app.dataset_page import DatasetPage

    callbacks=[]
    completed=Mock(); failed=Mock(); task=SimpleNamespace(
        signals=SimpleNamespace(complete=SimpleNamespace(connect=completed),failed=SimpleNamespace(connect=failed)),
    )
    fake=SimpleNamespace(
        current_path=None,cards={},header=Mock(),_editor_load_generation=0,_editor_load_task=None,
        state=SimpleNamespace(knowledge=Mock()),pool=SimpleNamespace(start=Mock()),
        characters=Mock(),_gallery_editor_loaded=Mock(),_gallery_editor_failed=Mock(),
        dataset=None,_readiness_context_fingerprint="",
        stage_tabs=SimpleNamespace(currentIndex=lambda:0,tabData=lambda _index:"unprepared"),
        state_filter=SimpleNamespace(currentData=lambda:"all"),
        projection_filter=SimpleNamespace(currentData=lambda:"all"),
        workflow_tabs=SimpleNamespace(currentIndex=lambda:0),isVisible=lambda:False,
    )
    fake._invalidate_editor_load=lambda:DatasetPage._invalidate_editor_load(fake)
    fake._editor_view_token=lambda:DatasetPage._editor_view_token(fake)
    monkeypatch.setattr(
        "qt_app.dataset_page.AsyncCallTask",
        lambda callback:(callbacks.append(callback) or task),
    )
    record=Mock(); report=object(); preview=object(); context=object()
    image_record=Mock(return_value=record)
    monkeypatch.setattr("qt_app.dataset_page.ImageRecord",image_record)
    inspector=Mock(); inspector.return_value.inspect.return_value=report
    monkeypatch.setattr("qt_app.dataset_page.ImageEvidenceInspector",inspector)
    monkeypatch.setattr("qt_app.dataset_page.QImage",Mock(return_value=preview))
    prepare=Mock(return_value=context)
    monkeypatch.setattr("qt_app.dataset_page.prepare_image_data_editor_context",prepare)

    DatasetPage._queue_data_editor_load(fake,tmp_path/"sample.png")

    image_record.assert_not_called(); fake.pool.start.assert_called_once_with(task,-1)
    prepare.assert_not_called()
    assert "in the background" in fake.header.set_status.call_args.args[0]

    path=tmp_path/"sample.png"
    assert callbacks[0]()==(
        1,path,False,-1,fake._editor_view_token(),record,report,preview,context,
    )
    prepare.assert_called_once_with(fake.state.knowledge,fake.characters)


def test_dataset_editor_ready_handoff_uses_prepared_context(monkeypatch):
    from qt_app.dataset_page import DatasetPage
    import qt_app.dataset_page as dataset_module

    queued=[]
    monkeypatch.setattr(dataset_module,"defer_editor_delivery",
        lambda owner,deliver,payload:queued.append((owner,deliver,payload)))

    record=Mock(); report=object(); preview=object(); context=object()
    path=Path("ready.png")
    fake=SimpleNamespace(
        _editor_load_generation=4,_editor_load_task=object(),header=Mock(),
        _run_data_editor_dialog=Mock(),_run_editor_queue_dialog=Mock(),
        _editor_request_current=Mock(return_value=True),
    )

    DatasetPage._gallery_editor_loaded(
        fake,(4,path,False,-1,(object(),),record,report,preview,context),
    )

    assert fake._editor_load_task is None
    fake._run_data_editor_dialog.assert_not_called()
    assert len(queued)==1
    owner,deliver,payload=queued.pop()
    deliver(owner,list(payload))
    fake._run_data_editor_dialog.assert_called_once_with(
        record,report,preview,_context_envelope=[context],
    )


def test_dataset_edit_action_reuses_current_record_and_report(tmp_path):
    from qt_app.dataset_page import DatasetPage

    path=tmp_path/"current.png"
    record=SimpleNamespace(image_path=path); report=object()
    fake=SimpleNamespace(
        current_record=record,current_report=report,
        _batch_conflict_context={"old":"state"},
        _queue_data_editor_load=Mock(return_value="queued"),
    )

    assert DatasetPage.edit_gallery_image(fake,str(path))=="queued"
    fake._queue_data_editor_load.assert_called_once_with(
        path,record=record,report=report,
    )
    assert fake._batch_conflict_context=={}


def test_setup_leave_summary_names_exact_pending_values_and_bounds_long_text(setup_page):
    _app,page,_settings=setup_page
    old_general=page.wd_general.value()
    page.wd_general.setValue(old_general+.05)
    long_prompt="Describe only visible details. "+"precise wording "*12
    page.joy_prompt.setPlainText(long_prompt)

    summary,details,count=page._pending_change_text()

    assert count==2
    assert "AI Configuration (2 changes)" in summary
    assert f"General Tags minimum confidence: {old_general:g} → {old_general+.05:g}" in summary
    prompt_line=next(line for line in summary.splitlines() if "Description instructions:" in line)
    assert prompt_line.endswith("…") and long_prompt not in summary
    assert long_prompt in details


def test_setup_leave_dialog_uses_explicit_navigation_and_close_actions(setup_page):
    _app,page,_settings=setup_page
    page.wd_general.setValue(page.wd_general.value()+.05)
    summary,details,count=page._pending_change_text()

    leave,leave_buttons=page._pending_changes_dialog(
        for_close=False,summary=summary,details=details,total=count,
    )
    close,close_buttons=page._pending_changes_dialog(
        for_close=True,summary=summary,details=details,total=count,
    )

    assert [leave_buttons[key].text() for key in ("save","discard","cancel")]==[
        "Save and Leave","Discard Changes","Return to Setup",
    ]
    assert [close_buttons[key].text() for key in ("save","discard","cancel")]==[
        "Save and Close","Discard Changes","Cancel",
    ]
    assert leave.defaultButton() is leave_buttons["cancel"]
    assert close.defaultButton() is close_buttons["cancel"]
    assert leave_buttons["save"].accessibleName()=="Save and Leave"
    assert "General Tags minimum confidence" in leave.accessibleDescription()
    leave.close(); close.close()


def test_setup_return_preserves_pending_values_and_discard_restores_exact_snapshot(setup_page):
    _app,page,_settings=setup_page
    original_general=page.wd_general.value()
    original_prompt=page.joy_prompt.toPlainText()
    page.wd_general.setValue(original_general+.05)
    page.joy_prompt.setPlainText("A deliberately staged replacement prompt.")

    with patch.object(page,"_pending_change_action",return_value="cancel"):
        assert page.confirm_leave() is False
    assert page.wd_general.value()==pytest.approx(original_general+.05)
    assert page.joy_prompt.toPlainText()=="A deliberately staged replacement prompt."
    assert page.has_unsaved_changes()

    with patch.object(page,"_pending_change_action",return_value="discard"):
        assert page.confirm_leave() is True
    assert page.wd_general.value()==original_general
    assert page.joy_prompt.toPlainText()==original_prompt
    assert not page.has_unsaved_changes()


def test_setup_reverted_and_immediate_save_values_do_not_appear_pending(setup_page):
    _app,page,settings=setup_page
    original=page.wd_general.value()
    page.wd_general.setValue(original+.05)
    page.wd_general.setValue(original)
    assert not page.has_unsaved_changes()

    settings.save.reset_mock()
    saved_use_wd=settings.suggest_wd_for_missing_tags
    page.use_wd.setChecked(not page.use_wd.isChecked())
    settings.save.assert_not_called()
    assert settings.suggest_wd_for_missing_tags==saved_use_wd
    assert not page.has_unsaved_changes()


def test_description_preset_previews_and_stages_only_visible_controls(setup_page):
    from core import JOYCAPTION_IDENTITY_GUIDANCE
    from qt_app.pages import DESCRIPTION_PRESETS

    app,page,_settings=setup_page
    assert all(
        JOYCAPTION_IDENTITY_GUIDANCE in preset["instructions"]
        for preset in DESCRIPTION_PRESETS.values()
    )
    advanced_before=(
        page.joy_min_tokens.value(),page.joy_beams.value(),
        page.joy_length_penalty.value(),page.joy_sample.isChecked(),
        page.joy_temperature.value(),page.joy_top_k.value(),
        page.joy_top_p.value(),page.joy_repetition.value(),
        page.joy_ngram.value(),page.joy_gpu.value(),
        page.joy_quantization.currentData(),
    )
    original_prompt=page.joy_prompt.toPlainText()
    original_tokens=page.joy_tokens.value()

    page.description_preset.setCurrentIndex(
        page.description_preset.findData("detailed")
    )
    app.processEvents()

    assert page.joy_prompt.toPlainText()==original_prompt
    assert page.joy_tokens.value()==original_tokens
    assert "Instructions will be replaced with:" in page.description_preset_preview.text()
    assert "Maximum Generated Tokens will be set to 384" in page.description_preset_preview.text()
    assert "Advanced generation controls will not change" in page.description_preset_preview.text()
    assert page.apply_description_preset_button.isEnabled()

    page.apply_description_preset_button.click(); app.processEvents()

    assert page.joy_prompt.toPlainText()!=original_prompt
    assert page.joy_tokens.value()==384
    assert advanced_before==(
        page.joy_min_tokens.value(),page.joy_beams.value(),
        page.joy_length_penalty.value(),page.joy_sample.isChecked(),
        page.joy_temperature.value(),page.joy_top_k.value(),
        page.joy_top_p.value(),page.joy_repetition.value(),
        page.joy_ngram.value(),page.joy_gpu.value(),
        page.joy_quantization.currentData(),
    )
    summary,_details,count=page._pending_change_text()
    assert count==2
    assert "Description instructions" in summary
    assert "Maximum generated tokens" in summary
    assert "384" in summary
    assert not page.apply_description_preset_button.isEnabled()


def test_describe_images_tasks_keep_one_unsaved_ai_configuration(setup_page):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest

    app,page,settings=setup_page
    page.show_section("ai","descriptions"); app.processEvents()
    assert page.description_tasks_nav.currentItem().text()=="Description Style"
    original_prompt=page.joy_prompt.toPlainText()
    page.description_preset.setFocus()
    QTest.keyClick(page.description_preset,Qt.Key_End)
    assert page.description_preset.currentData()=="detailed"
    QTest.mouseClick(page.apply_description_preset_button,Qt.LeftButton)
    style_prompt=page.joy_prompt.toPlainText()
    assert style_prompt!=original_prompt
    model_item=page.description_tasks_nav.item(1)
    QTest.mouseClick(page.description_tasks_nav.viewport(),Qt.LeftButton,
                     pos=page.description_tasks_nav.visualItemRect(model_item).center())
    assert page.description_tasks_content.currentIndex()==1
    original_gpu=page.joy_gpu.value()
    page.joy_gpu.setFocus()
    QTest.keyClick(page.joy_gpu,Qt.Key_Up)
    assert page.joy_gpu.value()==original_gpu+1
    assert settings.joycaption_gpu_index==original_gpu
    style_item=page.description_tasks_nav.item(0)
    QTest.mouseClick(page.description_tasks_nav.viewport(),Qt.LeftButton,
                     pos=page.description_tasks_nav.visualItemRect(style_item).center())
    assert page.joy_prompt.toPlainText()==style_prompt
    assert page.has_unsaved_changes()
    QTest.mouseClick(page.save_ai_button,Qt.LeftButton)
    assert not page.has_unsaved_changes()
    assert settings.joycaption_prompt==style_prompt
    assert settings.joycaption_gpu_index==original_gpu+1


def test_real_setup_describe_images_tasks_save_and_discard(
    monkeypatch,tmp_path,qt_test_scope,
):
    import json
    import os
    from PySide6.QtCore import Qt,QTimer
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication,QMessageBox
    from core import paths
    from qt_app import dataset_page,main_window
    from qt_app.main_window import TagManagerWindow

    monkeypatch.setenv("TAG_MANAGER_UI_TEST","1")
    monkeypatch.setattr(paths,"USER_DATA_DIR",tmp_path)
    monkeypatch.setattr(dataset_page,"USER_DATA_DIR",tmp_path)
    settings_path=tmp_path/"settings.json"
    monkeypatch.setattr(main_window,"SETTINGS_PATH",settings_path)
    settings=AppSettings()
    settings.check_dependencies_on_startup=False
    settings.check_updates_on_startup=False
    settings.restore_last_dataset=False
    settings.save(settings_path)
    settings.save=lambda:AppSettings.save(settings,settings_path)
    app=qt_test_scope.app
    capture_dir=os.environ.get("COLLECTIGEN_DESCRIPTION_TASK_CAPTURE_DIR")
    captures=[]
    if capture_dir:
        import qt_visual_test as visual
        from PySide6.QtGui import QFont,QFontDatabase
        from qt_app.theme import apply_theme
        font_root=Path(os.environ.get("WINDIR","C:/Windows"))/"Fonts"
        for name in ("segoeui.ttf","segoeuib.ttf"):
            assert QFontDatabase.addApplicationFont(str(font_root/name))>=0
        app.setFont(QFont("Segoe UI",10))
        apply_theme(app,os.environ.get("COLLECTIGEN_DESCRIPTION_TASK_THEME","dark"),False)
        output=Path(capture_dir)
        output.mkdir(parents=True,exist_ok=True)
        monkeypatch.setattr(visual,"OUTPUT",output)

    def capture(window,name):
        if capture_dir:
            captures.append(visual.capture(app,window,name,1920,1080))

    def choose(view,label):
        item=next(view.item(index) for index in range(view.count())
                  if label in view.item(index).text())
        view.scrollToItem(item)
        QTest.mouseClick(view.viewport(),Qt.LeftButton,
                         pos=view.visualItemRect(item).center())

    def open_description(window):
        choose(window.navigation,"Setup")
        page=window.setup_page
        choose(page.navigator.section_list,"AI Tools & Models")
        tabs=page.ai_sections.tabBar()
        index=next(index for index in range(tabs.count())
                   if tabs.tabText(index)=="Describe Images")
        QTest.mouseClick(tabs,Qt.LeftButton,pos=tabs.tabRect(index).center())
        assert page.description_tasks_nav.currentItem().text()=="Description Style"
        return page

    window=qt_test_scope.show(TagManagerWindow(
        settings=settings,genuinely_new_profile=False,
    ),size=(1920,1080))
    page=open_description(window)
    capture(window,"01_style_start")
    page.description_preset.setFocus()
    QTest.keyClick(page.description_preset,Qt.Key_End)
    assert page.description_preset.currentData()=="detailed"
    QTest.mouseClick(page.apply_description_preset_button,Qt.LeftButton)
    assert page.has_unsaved_changes()
    choose(page.description_tasks_nav,"Model & Device")
    assert page.description_tasks_content.currentIndex()==1
    capture(window,"02_model_task_pending_style")
    choose(page.description_tasks_nav,"Description Style")
    assert page.joy_tokens.value()==384
    assert page.save_ai_button.isVisible() and page.save_ai_button.isEnabled()
    QTest.mouseClick(page.save_ai_button,Qt.LeftButton)
    assert not page.has_unsaved_changes()
    saved=AppSettings.load(settings_path)
    assert saved.joycaption_max_new_tokens==384
    capture(window,"03_saved_style")
    window.close(); assert not window.isVisible()

    saved.save=lambda:AppSettings.save(saved,settings_path)
    window=qt_test_scope.show(TagManagerWindow(
        settings=saved,genuinely_new_profile=False,
    ),size=(1920,1080))
    page=open_description(window)
    assert page.joy_tokens.value()==384
    choose(page.description_tasks_nav,"Model & Device")
    original_gpu=page.joy_gpu.value()
    page.joy_gpu.setFocus()
    QTest.keyClick(page.joy_gpu,Qt.Key_Up)
    assert page.joy_gpu.value()==original_gpu+1
    choose(page.description_tasks_nav,"Description Style")
    QTest.mouseClick(page.advanced_toggle,Qt.LeftButton)
    assert page.advanced_toggle.isChecked()
    assert page.joy_gpu.value()==original_gpu+1
    capture(window,"04_expert_draft")
    dismissed=[]

    def discard_visible_prompt():
        dialog=next((widget for widget in QApplication.topLevelWidgets()
                     if isinstance(widget,QMessageBox) and widget.isVisible()),None)
        assert dialog is not None
        discard=next(button for button in dialog.buttons()
                     if button.objectName()=="discardPendingSetupChanges")
        QTest.mouseClick(discard,Qt.LeftButton)
        dismissed.append(True)

    QTimer.singleShot(0,discard_visible_prompt)
    choose(window.navigation,"Dashboard")
    assert dismissed
    assert AppSettings.load(settings_path).joycaption_gpu_index==original_gpu
    if capture_dir:
        (output/"report.json").write_text(
            json.dumps({"captures":captures},indent=2,default=str),encoding="utf-8",
        )
        assert all(not capture["issues"] for capture in captures)


def test_description_length_floor_and_truncation_guidance_are_visible(setup_page):
    _app,page,_settings=setup_page

    assert page.joy_tokens.minimum()==256
    page.joy_tokens.setValue(100)
    assert page.joy_tokens.value()==256
    assert "256 tokens" in page.joy_token_guidance.text()
    assert "last sentence" in page.joy_token_guidance.text()
    assert "no token cap guarantees" in page.joy_tokens.toolTip()


def test_setup_save_failure_keeps_staged_controls_and_restores_settings_object(setup_page):
    app,page,settings=setup_page
    old_setting=settings.wd_general_threshold
    old_use_wd=settings.suggest_wd_for_missing_tags
    page.automation_mode.setCurrentIndex(page.automation_mode.findData("analyze"))
    app.processEvents()
    page.apply_automation_preset_button.click(); app.processEvents()
    assert page.has_unsaved_changes()
    staged=page.wd_general.value()+.05
    page.wd_general.setValue(staged)
    settings.save.side_effect=OSError("simulated read-back failure")

    with patch("qt_app.pages.QMessageBox.critical") as critical:
        assert page.save_ai() is False

    assert settings.wd_general_threshold==old_setting
    assert settings.suggest_wd_for_missing_tags==old_use_wd
    assert page.wd_general.value()==pytest.approx(staged)
    assert page.has_unsaved_changes()
    assert "Pending changes (not saved):" in page.automation_example.text()
    assert page.sections.currentIndex()==3
    critical.assert_called_once()


def test_setup_save_and_leave_reuses_section_save_and_clears_pending_state(setup_page):
    _app,page,settings=setup_page
    page.wd_batch_size.setValue(page.wd_batch_size.value()+1)

    with patch.object(page,"_pending_change_action",return_value="save"):
        assert page.confirm_leave() is True

    settings.save.assert_called()
    assert settings.wd_batch_size==page.wd_batch_size.value()
    assert not page.has_unsaved_changes()


def test_ai_model_storage_uses_ai_setup_and_preserves_shared_setting(setup_page,tmp_path):
    _app,page,settings=setup_page
    assert "ai_models_directory" in page.storage_fields
    assert not hasattr(page.dependency_panel,"model_root")

    page.dependency_panel.refresh=Mock(); settings.save.reset_mock()
    target=str(tmp_path/"other-models")
    page.storage_fields["ai_models_directory"].setText(target)
    page.storage_fields["ai_models_directory"].editingFinished.emit()
    settings.save.assert_not_called()
    page.folder_locations.save_group("analysis")
    assert settings.ai_models_directory==target
    settings.save.assert_called_once(); page.dependency_panel.refresh.assert_called_once()


def test_setup_folder_search_reveals_canonical_editor_without_saving(setup_page):
    _app,page,settings=setup_page
    settings.save.reset_mock()
    for query,key in (("protected image backups","external_write_backup_directory"),
                      ("manual resize versions","output_root"),
                      ("acquired model folder","default_destination")):
        page.navigator.search.setText(query)
        matches=[target for target in page.navigator.destinations()
                 if target.control is page.folder_locations.fields[key]]
        assert len(matches)==1
        page.navigator.activate_destination(matches[0])
        assert page.navigator.current_section==("ai_models_runtime" if key=="default_destination" else "libraries_storage")
    settings.save.assert_not_called()


def test_model_locations_and_generation_routes_use_ai_setup_without_duplicate_controls(setup_page):
    app,page,settings=setup_page
    settings.save.reset_mock()
    page.show_section("ai","locations"); app.processEvents()
    assert page.navigator.current_section=="ai_models_runtime"
    assert page.model_locations_panel.isVisible()
    for group in ("analysis","models"):
        assert page.model_locations_panel.isAncestorOf(page.folder_locations.groups[group])
    assert page.folder_locations.group_status["models"].isVisible()
    page.model_locations_nav.setCurrentRow(2)
    app.processEvents()
    assert page.folder_locations.group_status["analysis"].isVisible()
    assert not page.model_locations_panel.isAncestorOf(page.folder_locations.groups["app"])
    page.show_section("components_downloads","local_generation"); app.processEvents()
    assert page.navigator.current_section=="ai_models_runtime"
    assert page.swarm_runtime.isVisible()
    page.show_section("ai","upscale"); app.processEvents()
    assert page.resize_readiness.isVisible()
    assert "Generative upscale" in page.resize_readiness.text()
    settings.save.assert_not_called()


def test_recycle_storage_is_explicit_and_overlap_is_rejected_before_save(
    setup_page,tmp_path,
):
    _app,page,settings=setup_page
    assert "recycle_directory" in page.storage_fields
    assert "machine-local" in page.storage_status.text()
    ingest=tmp_path/"incoming"; ingest.mkdir()
    settings.save.reset_mock()
    page.storage_fields["ingest_directory"].setText(str(ingest))
    page.storage_fields["recycle_directory"].setText(str(ingest/"recycle"))
    with patch("qt_app.pages.QMessageBox.warning") as warning:
        page.save_storage()
    settings.save.assert_not_called()
    warning.assert_called_once()
    assert "Nothing was saved" in page.storage_status.text()


def test_named_library_setup_switches_active_profile_without_moving_files(setup_page):
    _app,page,settings=setup_page
    root=Path(settings.ai_models_directory).parent
    private_root=root/"private-library"; private_root.mkdir()
    shared_root=root/"shared-library"; shared_root.mkdir()
    private=LibraryProfile.create("Private",private_root,LibraryRole.LOCAL_ONLY)
    shared=LibraryProfile.create("Studio NAS",shared_root,LibraryRole.NETWORK_SHARED)
    page.library_registry.add(private); page.library_registry.add(shared)
    page._persist_library_registry(active_library_id=private.stable_id)

    changed=Mock(); page.library_profile_changed.connect(changed)
    page.library_table.selectRow(1)
    assert page.library_table.item(1,1).text()=="Network / Shared"
    assert "shared storage" in page.library_guidance.text()
    page.activate_library()

    assert settings.active_library_id==shared.stable_id
    assert settings.working_directory==str(shared_root)
    assert page.library_table.item(1,3).text()=="Default • Included"
    assert not page.remove_library_button.isEnabled()
    changed.assert_called_once_with(shared.stable_id)


def test_cloud_drive_type_explains_available_offline_behavior(setup_page,tmp_path):
    from qt_app.library_profile_dialog import LibraryProfileDialog

    app,page,_settings=setup_page
    cloud=LibraryProfile.create(
        "Friends Drive",tmp_path/"cloud",LibraryRole.CLOUD_SYNCED,
    )
    dialog=LibraryProfileDialog(page.library_registry,page,profile=cloud)
    dialog.show(); app.processEvents()

    assert dialog.role.currentText()=="Cloud Drive / Synced Folder"
    assert "Saving does not scan" in dialog.intro.text()
    assert "virtual drive" in dialog.guidance.text()
    assert "Files available offline work normally" in dialog.role.toolTip()
    assert "does not restrict ordinary work" in dialog.role.toolTip()
    assert "does not configure the provider" in dialog.role_label.toolTip()

    dialog.close(); app.processEvents()


def test_cloud_library_status_counts_files_ready_locally(setup_page,tmp_path):
    _app,page,settings=setup_page
    cloud=LibraryProfile.create(
        "Friends Drive",tmp_path/"cloud",LibraryRole.CLOUD_SYNCED,
    )
    page.library_registry.add(cloud)
    summary=SimpleNamespace(
        images=8,online_only=2,conflicts=1,read_only=0,unavailable=0,
    )
    page.state=SimpleNamespace(dataset=SimpleNamespace(
        library_availability=lambda _library_id:"current",
        manager=lambda _library_id:SimpleNamespace(summary=summary),
    ))
    settings.active_library_id=cloud.stable_id

    page._refresh_library_profiles(select_id=cloud.stable_id)

    status=page.library_table.item(0,3).text()
    assert "5 ready locally" in status
    assert "2 online-only" in status
    assert "1 sync conflict" in status


def test_partial_capability_presents_one_primary_next_action(setup_page):
    from PySide6.QtCore import Qt
    from core import WD_TAGGER_MODELS

    app,page,settings=setup_page
    missing_id=next(model_id for model_id in WD_TAGGER_MODELS if model_id not in settings.enabled_wd_taggers)
    page.show_section("ai","components"); app.processEvents()
    panel=page.dependency_panel; panel.focus_capability("wd",[missing_id]); panel.refresh(); app.processEvents()

    assert panel.capability_status["wd"].text().startswith("Partially ready")
    assert (
        panel.wd_button.isVisible()
        and panel.wd_button.text()=="Review AI Tag Setup…"
    )
    assert panel.wd_button.property("primary") is True
    assert panel.wd_manage_button.isVisible() and panel.wd_manage_button.text()=="Manage AI Tags…"
    assert panel.wd_manage_button.accessibleName()=="Manage AI Tag components"
    assert panel.joy_manage_button.text()=="Manage AI Descriptions…"
    assert panel.joy_manage_button.accessibleName()=="Manage AI Description components"
    assert panel.capability_groups["application"].title()=="Application && Metadata"
    assert panel.capability_groups["optional"].title()=="AI Models"
    assert panel.capability_status["wd"].parentWidget() is panel.capability_rows["wd"]
    assert panel.capability_status["wd"].alignment()&Qt.AlignRight
    assert panel.wd_button.parentWidget() is panel.capability_actions["wd"]
    assert panel.wd_manage_button.parentWidget() is panel.capability_actions["wd"]
    assert panel.joy_manage_button.parentWidget() is panel.capability_actions["joy"]
    assert panel.capability_actions["wd"].objectName()=="capabilityActions"
    assert panel.capability_actions["wd"].parentWidget() is panel.capability_rows["wd"]
    assert panel.capability_actions["joy"].parentWidget() is panel.capability_rows["joy"]
    assert panel.capability_rows["wd"].objectName()=="capabilityRow"
    assert panel.capability_rows["wd"].property("capabilityKind")=="optional"
    assert panel.capability_rows["application"].property("capabilityKind")=="application"


def test_contextual_component_focus_discloses_other_tools_and_restores_ordinary_setup(setup_page):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest

    app,page,_settings=setup_page
    page.set_preparation_return_available(True)
    page.open_dependencies("wd")
    app.processEvents()
    panel=page.dependency_panel
    assert panel.title_label.text()=="Set up AI Tags"
    assert panel.show_all_setup_button.isVisible()
    assert panel.capability_rows["wd"].isVisible()
    assert not panel.capability_rows["joy"].isVisible()
    assert not panel.capability_groups["application"].isVisible()
    assert not panel.offline_group.isVisible()
    assert panel.wd_button.hasFocus()

    QTest.mouseClick(panel.show_all_setup_button,Qt.LeftButton)
    assert panel.capability_rows["joy"].isVisible()
    assert panel.capability_groups["application"].isVisible()
    assert panel.task_tabs.tabBar().isVisible()
    panel.select_task("offline")
    assert panel.offline_group.isVisible()
    panel.select_task("inventory")
    assert panel.table.isVisible()
    assert page.preparation_return_panel.isVisible()
    QTest.mouseClick(panel.show_all_setup_button,Qt.LeftButton)
    assert panel.task_tabs.currentIndex()==panel.task_indexes["install"]
    assert not panel.task_tabs.tabBar().isVisible()
    assert panel.capability_rows["wd"].isVisible()
    QTest.mouseClick(panel.show_all_setup_button,Qt.LeftButton)
    panel.select_task("offline")

    page.set_preparation_return_available(False)
    app.processEvents()
    assert panel.title_label.text()=="Components and downloads"
    assert not panel.show_all_setup_button.isVisible()
    assert panel.capability_rows["joy"].isVisible()
    assert panel.task_tabs.tabBar().isVisible()
    panel.select_task("offline")
    assert panel.offline_group.isVisible()


def test_ai_tag_setup_chooser_explains_presets_models_and_consensus(setup_page):
    from core import WD_TAGGER_MODELS
    from core.dependencies import WD_SETUP_PRESETS
    from qt_app.dependency_dialog import WdSetupSelectionDialog

    app,page,settings=setup_page
    panel=page.dependency_panel
    settings.save.reset_mock()
    dialog=WdSetupSelectionDialog(
        panel.service,settings.enabled_wd_taggers,
        settings.wd_consensus_minimum,panel,
    )
    dialog.show(); app.processEvents()
    try:
        assert [
            dialog.preset.itemText(index)
            for index in range(dialog.preset.count())
        ]==[
            "Fastest","Balanced (Recommended)",
            "Highest Published-F1 Pair (Slower)",
            "Most Capable (Slowest)","Custom",
        ]
        dialog.preset.setCurrentIndex(dialog.preset.findData("high_f1_pair"))
        app.processEvents()
        model_ids,minimum,label=dialog.selected_configuration()
        assert model_ids==WD_SETUP_PRESETS["high_f1_pair"].model_ids
        assert minimum==2
        assert label=="Highest Published-F1 Pair (Slower)"
        assert "two included models with the highest published" in dialog.summary.text()
        assert all(model_id in WD_TAGGER_MODELS for model_id in model_ids)
        assert dialog.continue_button.isEnabled()

        dialog.model_checks[model_ids[-1]].setChecked(False)
        app.processEvents()
        assert dialog.preset.currentData()=="custom"
        assert dialog.consensus.maximum()==1
        assert "Selected: 1 model" in dialog.summary.text()
        settings.save.assert_not_called()
    finally:
        dialog.close(); app.processEvents()


def test_standalone_dependency_dialog_keeps_compact_inline_capability_rows(
    setup_page,
):
    from qt_app.dependency_dialog import DependencyDialog

    app,_page,settings=setup_page
    dialog=DependencyDialog(settings,embedded=False)
    dialog.resize(900,600); dialog.show(); app.processEvents()

    assert dialog.content_scroll is not None
    for key in ("application","metadata","wd","joy"):
        group=(
            dialog.capability_groups["optional"]
            if key in {"wd","joy"} else
            dialog.capability_groups["application"]
        )
        row=dialog.capability_rows[key]
        actions=dialog.capability_actions[key]
        assert row.height()>=row.minimumHeight()
        assert row.height()<=64
        assert group.rect().contains(row.geometry())
        assert actions.parentWidget() is row
        if actions.width()>0 and actions.height()>0:
            assert row.rect().contains(actions.geometry())

    dialog.close(); app.processEvents()


def test_setup_value_control_scrolls_the_page_without_changing_value(setup_page):
    from PySide6.QtCore import QPoint,QPointF,Qt
    from PySide6.QtGui import QWheelEvent
    from PySide6.QtWidgets import QScrollArea

    app,page,_settings=setup_page
    page.show_section("ai","sdxl"); page.resize(700,420)
    page.tagger_toggle.setChecked(True)
    page.ai_sections.currentWidget().show(); page.ai_sections.currentWidget().layout().activate(); app.processEvents()
    page.wd_batch_size.clearFocus(); page.setFocus(); app.processEvents()
    scroll=page.ai_sections.currentWidget().findChild(QScrollArea); assert scroll.verticalScrollBar().maximum()>0
    scroll.verticalScrollBar().setValue(0)
    before=page.wd_batch_size.value()
    event=QWheelEvent(
        QPointF(5,5),QPointF(5,5),QPoint(),QPoint(0,-120),
        Qt.NoButton,Qt.NoModifier,Qt.ScrollUpdate,False,
    )
    app.sendEvent(page.wd_batch_size,event)
    assert page.wd_batch_size.value()==before
    assert scroll.verticalScrollBar().value()>0

    page.wd_batch_size.setFocus(); app.processEvents()
    scroll.verticalScrollBar().setValue(0)
    focused_before=page.wd_batch_size.value()
    focused_event=QWheelEvent(
        QPointF(5,5),QPointF(5,5),QPoint(),QPoint(0,-120),
        Qt.NoButton,Qt.NoModifier,Qt.ScrollUpdate,False,
    )
    app.sendEvent(page.wd_batch_size,focused_event)
    assert page.wd_batch_size.value()==focused_before
    assert scroll.verticalScrollBar().value()>0

    page.wd_batch_size.stepUp()
    assert page.wd_batch_size.value()>focused_before

    page.wd_provider.setFocus(); app.processEvents()
    scroll.verticalScrollBar().setValue(0)
    provider_before=page.wd_provider.currentIndex()
    provider_event=QWheelEvent(
        QPointF(5,5),QPointF(5,5),QPoint(),QPoint(0,-120),
        Qt.NoButton,Qt.NoModifier,Qt.ScrollUpdate,False,
    )
    app.sendEvent(page.wd_provider,provider_event)
    assert page.wd_provider.currentIndex()==provider_before
    assert scroll.verticalScrollBar().value()>0


def test_model_card_links_use_the_canonical_component_manager(setup_page):
    _app,page,_settings=setup_page
    model_id=next(iter(page.wd_taggers))
    status=page._model_status_html(model_id,ready=False,seconds=None)
    assert ">Download Needed<" in status
    assert ">Run Benchmark<" in status
    assert ">Official Model Card<" in status
    page.manage_ai_components=Mock(); page.benchmark_ai=Mock()
    page._model_status_link(model_id,"action:download")
    page._model_status_link(model_id,"action:benchmark")
    page.manage_ai_components.assert_called_once_with("wd",model_id)
    page.benchmark_ai.assert_called_once_with([model_id])


def test_model_configuration_buttons_name_and_open_the_canonical_managers(
    setup_page,
):
    _app,page,settings=setup_page
    page.manage_ai_components=Mock()

    assert page.manage_tag_components_button.text()=="Manage AI Tag Components…"
    assert (
        page.manage_description_components_button.text()
        =="Manage AI Description Components…"
    )
    page.manage_tag_components_button.click()
    page.manage_description_components_button.click()

    assert page.manage_ai_components.call_args_list==[
        call("wd"),call("joy",settings.plain_language_model),
    ]


def test_missing_model_benchmark_offers_setup_and_only_navigates_when_accepted(setup_page):
    from core import WD_TAGGER_MODELS

    _app,page,settings=setup_page
    missing_id=next(model_id for model_id in WD_TAGGER_MODELS if model_id not in settings.enabled_wd_taggers)
    page.show_section("ai","sdxl")
    page.dependency_panel.focus_capability=Mock()
    page.dependency_panel.setup_wd=Mock(side_effect=[False,True])

    page.benchmark_ai([missing_id])
    page.dependency_panel.focus_capability.assert_called_once_with("wd",[missing_id])
    assert page.sections.currentIndex()==3
    assert page.ai_sections.currentIndex()==0

    page.benchmark_ai([missing_id])
    assert page.sections.currentIndex()==4


def test_model_setup_prompt_names_the_requested_model_and_starts_only_on_yes(setup_page):
    from PySide6.QtWidgets import QMessageBox
    from core import WD_TAGGER_MODELS

    _app,page,settings=setup_page
    missing_id=next(model_id for model_id in WD_TAGGER_MODELS if model_id not in settings.enabled_wd_taggers)
    panel=page.dependency_panel; panel.focus_capability("wd",[missing_id]); panel.run_task=Mock()
    panel._choose_wd_setup_configuration=Mock(
        return_value=((missing_id,),1,"Custom"),
    )
    previous_models=list(settings.enabled_wd_taggers)
    previous_consensus=settings.wd_consensus_minimum
    settings.save.reset_mock()

    with patch("qt_app.dependency_dialog.QMessageBox.question",return_value=QMessageBox.No) as question:
        assert panel.setup_wd() is False
    prompt=question.call_args.args[2]
    assert "Everything runs on this computer" not in prompt
    assert "AI Tag generation runs locally" in prompt
    assert "Images are not uploaded" in prompt
    assert "may connect to the internet" in prompt
    assert "Continue with setup?" in prompt
    assert "Selected setup: Custom" in prompt
    assert "require at least 1 matching vote" in prompt
    assert panel.service.wd_component_name(missing_id) in prompt
    assert "Hugging Face" in prompt
    assert "Apache-2.0" in prompt
    panel.run_task.assert_not_called()
    assert settings.enabled_wd_taggers==previous_models
    assert settings.wd_consensus_minimum==previous_consensus
    settings.save.assert_not_called()

    with patch("qt_app.dependency_dialog.QMessageBox.question",return_value=QMessageBox.Yes):
        assert panel.setup_wd() is True
    panel.run_task.assert_called_once()
    assert settings.enabled_wd_taggers==[missing_id]
    assert settings.wd_consensus_minimum==1
    settings.save.assert_called_once()

    panel.run_task.reset_mock()
    original_component=panel.service.component
    with patch.object(
        panel.service,"component",
        side_effect=lambda name: Mock(installed=True) if name==DependencyService.JOY_HARDWARE_COMPONENT else original_component(name),
    ), patch("qt_app.dependency_dialog.QMessageBox.question",return_value=QMessageBox.No) as question:
        panel.setup_joy()
    assert "Llama 3.1 Community License" in question.call_args.args[2]
    assert "Built with Llama" in question.call_args.args[2]
    assert "Acceptable Use Policy" in question.call_args.args[2]
    assert "huggingface.co/fancyfeast" in question.call_args.args[2]
    panel.run_task.assert_not_called()


def test_joycaption_setup_stops_before_confirmation_without_nvidia(setup_page):
    _app,page,_settings=setup_page
    panel=page.dependency_panel; panel.run_task=Mock()
    original_component=panel.service.component

    with patch.object(
        panel.service,"component",
        side_effect=lambda name: Mock(installed=False) if name==DependencyService.JOY_HARDWARE_COMPONENT else original_component(name),
    ), patch("qt_app.dependency_dialog.QMessageBox.question") as question:
        assert panel.setup_joy() is False

    question.assert_not_called()
    panel.run_task.assert_not_called()
    assert "requires an NVIDIA GPU" in panel.status.text()


def test_missing_ai_models_cannot_be_selected_until_downloaded(setup_page):
    from core import WD_TAGGER_MODELS

    app,page,settings=setup_page
    ready_id=settings.enabled_wd_taggers[0]
    missing_id=next(model_id for model_id in WD_TAGGER_MODELS if model_id!=ready_id)
    assert page.wd_taggers[ready_id].isEnabled() and page.wd_taggers[ready_id].isChecked()
    assert not page.wd_taggers[missing_id].isEnabled()
    assert not page.wd_taggers[missing_id].isChecked()

    page.wd_taggers[missing_id].setChecked(True)
    with patch("qt_app.pages.QMessageBox.warning") as warning:
        page.save_ai()
    assert warning.call_args.args[1]=="Download models before enabling them"
    assert not page.wd_taggers[missing_id].isChecked()
    settings.save.assert_not_called()

    missing_dir=Path(settings.ai_models_directory)/WD_TAGGER_MODELS[missing_id][1]
    missing_dir.mkdir(parents=True); (missing_dir/"model.onnx").write_bytes(b"model")
    page._refresh_ai_availability(); app.processEvents()
    assert not page.wd_taggers[missing_id].isEnabled()

    (missing_dir/"selected_tags.csv").write_text("name,category\n",encoding="utf-8")
    page._refresh_ai_availability(); app.processEvents()

    assert page.wd_taggers[missing_id].isEnabled()
    assert not page.wd_taggers[missing_id].isChecked()
    page.wd_taggers[missing_id].setChecked(True)
    assert page.wd_taggers[missing_id].isChecked()


def test_ai_workflow_explains_stages_and_maximum_safe_automation(setup_page,monkeypatch):
    from core import WD_TAGGER_MODELS

    app,page,settings=setup_page
    assert page.automation_mode.itemText(0)=="Choose an optional preset…"
    assert page.automation_mode.currentData()==""
    assert page.save_ai_button.text()=="Save AI Configuration"
    assert not page.apply_automation_preset_button.isEnabled()
    assert page.automation_mode.accessibleName()=="Optional AI configuration preset"
    assert "without changing or saving" in page.automation_mode.accessibleDescription()
    assert page.use_wd.text()=="Generate AI Tags"
    assert page.auto_run_wd.text()=="Generate After Library Checks"
    assert page.auto_merge_ai.text()=="Confirm Safe Tags After Library Checks"
    assert page.auto_merge_ai.isEnabled()
    assert "required second vote" in page.auto_merge_ai.toolTip()
    page.auto_merge_ai.setChecked(True); app.processEvents()
    assert page.wd_consensus.minimum()==2
    assert page.wd_consensus.value()==2
    page.auto_merge_ai.setChecked(False); app.processEvents()
    assert page.wd_consensus.minimum()==1

    second_id=next(model_id for model_id in WD_TAGGER_MODELS if model_id not in settings.enabled_wd_taggers)
    second_dir=Path(settings.ai_models_directory)/WD_TAGGER_MODELS[second_id][1]
    second_dir.mkdir(parents=True); (second_dir/"model.onnx").write_bytes(b"model")
    (second_dir/"selected_tags.csv").write_text("name,category\n",encoding="utf-8")
    monkeypatch.setattr(DependencyService,"_profile_installed_issues",Mock(return_value=[]))
    monkeypatch.setattr(DependencyService,"_distribution_version",Mock(return_value="1"))
    monkeypatch.setattr(DependencyService,"_loadable",Mock(return_value=True))
    monkeypatch.setattr("core.dependencies.shutil.which",Mock(return_value="nvidia-smi.exe"))
    monkeypatch.setattr("core.dependencies.WDEva02Backend.device_label",Mock(return_value="NVIDIA GPU (CUDA)"))
    page._refresh_ai_availability()
    app.processEvents(); settings.save.reset_mock()
    before=page._ai_control_values()
    saved_auto_run=settings.auto_run_wd_on_managed_images
    saved_auto_merge=settings.auto_merge_ai_tags
    saved_consensus=settings.wd_consensus_minimum

    page.automation_mode.setCurrentIndex(page.automation_mode.findData("maximum")); app.processEvents()

    assert page._ai_control_values()==before
    assert settings.auto_run_wd_on_managed_images==saved_auto_run
    assert settings.auto_merge_ai_tags==saved_auto_merge
    settings.save.assert_not_called()
    assert page.apply_automation_preset_button.isEnabled()
    preview=page.automation_preset_preview.text()
    assert "Manual / On-Demand Analysis" in preview
    assert "After Library Checks" in preview
    assert "During Prepare" in preview
    assert " → " in preview
    assert "nothing is saved until Save AI Configuration" in preview
    preview_values=dict(page._automation_preview_plan["values"])

    page.apply_automation_preset_button.click(); app.processEvents()

    assert page._ai_control_values()==preview_values
    assert sum(control.isChecked() for control in page.wd_taggers.values())>=2
    assert page.auto_run_wd.isChecked() and page.auto_merge_ai.isChecked()
    assert page.wd_consensus.value()==2
    assert page.wd_consensus.minimum()==2
    assert settings.auto_run_wd_on_managed_images==saved_auto_run
    assert settings.auto_merge_ai_tags==saved_auto_merge
    settings.save.assert_not_called()
    assert not page.save_ai_button.isHidden() and page.save_ai_button.isEnabled()
    assert page.has_unsaved_changes()
    pending,_details,count=page._pending_change_text()
    assert count>=5
    assert "Enabled AI Tag models" in pending
    assert "Generate AI Tags after library checks" in pending
    assert "Confirm Safe Tags after library checks" in pending
    example=page.automation_example.text()
    assert "After library checks:" in example
    assert "During Prepare:" in example
    assert "at least 2 independent votes" in page.automation_example.toolTip()
    assert page.wd_consensus_label.text()=="Minimum Tag votes"
    assert page.wd_consensus.maximum()==3
    assert "TXT or Metadata" in page.wd_consensus.toolTip()
    assert "remain review findings" in page.automation_example.toolTip()

    assert page.save_ai() is True
    assert settings.auto_run_wd_on_managed_images==saved_auto_run
    assert settings.auto_merge_ai_tags==saved_auto_merge
    assert settings.wd_consensus_minimum==saved_consensus
    settings.save.assert_called_once()
    page.show_section("ai","overview"); app.processEvents()
    assert not page.tag_generation.isVisible()
    assert not page.tag_changes.isVisible()
    # Automatic behavior now has its own canonical Rules & Automation workspace.
    assert not page.open_automation_behavior_button.isVisible()


@pytest.mark.parametrize("mode",["review","analyze","maximum"])
def test_ai_workflow_every_starting_point_is_preview_only(setup_page,mode):
    app,page,settings=setup_page
    before=page._ai_control_values()
    saved={
        "suggest_wd_for_missing_tags":settings.suggest_wd_for_missing_tags,
        "auto_run_wd_on_managed_images":settings.auto_run_wd_on_managed_images,
        "auto_merge_ai_tags":settings.auto_merge_ai_tags,
    }
    settings.save.reset_mock()

    page.automation_mode.setCurrentIndex(page.automation_mode.findData(mode))
    app.processEvents()

    assert page._ai_control_values()==before
    assert {
        key:getattr(settings,key) for key in saved
    }==saved
    settings.save.assert_not_called()
    assert page._automation_preview_plan["mode"]==mode
    assert page.automation_preset_preview.text().endswith(
        "Nothing changes until Stage Preset Changes; nothing is saved until "
        "Save AI Configuration."
    )


def test_ai_workflow_discard_restores_snapshot_and_clears_preview(setup_page):
    app,page,settings=setup_page
    before=page._ai_control_values()
    settings.save.reset_mock()
    page.automation_mode.setCurrentIndex(page.automation_mode.findData("analyze"))
    app.processEvents()
    assert page.apply_automation_preset_button.isEnabled()

    page.apply_automation_preset_button.click(); app.processEvents()
    assert page._ai_control_values()!=before
    assert page.has_unsaved_changes()

    page._discard_section("ai"); app.processEvents()

    assert page._ai_control_values()==before
    assert not page.has_unsaved_changes()
    assert page.automation_mode.currentData()==""
    assert page._automation_preview_plan is None
    assert not page.apply_automation_preset_button.isEnabled()
    assert "No preset selected" in page.automation_preset_preview.text()
    settings.save.assert_not_called()


def test_ai_overview_separates_saved_presets_and_installed_state(setup_page):
    app,page,_settings=setup_page
    page.show_section("ai","overview")
    assert page.saved_automation_status.text().startswith(
        "Saved AI configuration"
    )
    assert "No preset selected" in page.automation_preset_preview.text()
    assert "Installed means" in page.overview_capability_note.text()
    assert page.overview_tag_status.text().startswith("AI Tags:")
    assert "downloaded" not in page.overview_tag_status.text()
    assert page.overview_description_status.text().startswith("AI Descriptions:")
    assert "selected model" in page.overview_description_status.text()
    assert page.installed_ai_review.title()=="Review Installed AI"
    assert page.ai_evaluation_button.parentWidget() is page.installed_ai_review
    assert page.ai_evaluation_button.text()=="Compare Tag and Description Models…"
    assert not hasattr(page,"overview_tags_button")
    assert not hasattr(page,"overview_descriptions_button")
    assert not hasattr(page,"overview_components_button")

    page.wd_general.setValue(page.wd_general.value()+.05)
    assert page.has_unsaved_changes()

    page.show_section("ai","sdxl"); app.processEvents()
    assert page.ai_sections.currentIndex()==0
    assert page.has_unsaved_changes()

    page.show_section("ai","descriptions"); app.processEvents()
    assert page.ai_sections.currentIndex()==1
    assert page.has_unsaved_changes()
    assert page.save_ai_button.isVisible() and page.save_ai_button.isEnabled()

    page.show_section("ai","components"); app.processEvents()
    assert page.sections.currentIndex()==4
    assert page.has_unsaved_changes()

    page.show_section("ai","descriptions"); app.processEvents()
    assert page.sections.currentIndex()==3
    assert page.ai_sections.currentIndex()==1
    assert page.save_ai_button.isVisible() and page.save_ai_button.isEnabled()


def test_setup_preparation_defaults_match_shared_controls_and_save(setup_page):
    app,page,settings=setup_page
    saved_behavior=(
        settings.prepare_confidence_preset,
        settings.prepare_tag_vote_minimum,
        settings.prepare_external_evidence_vote,
        settings.prepare_confirm_safe_tags,
        settings.prepare_preferred_descriptions,
    )

    assert page.tag_generation.title()=="AI Generation"
    assert page.tag_changes.title()=="Automatic Changes"
    assert page.description_generation.title()=="AI Generation"
    assert page.description_changes.title()=="Automatic Changes"
    assert page.tag_model_panel.title()=="Tag Analysis Models"
    assert page.joy_benchmark_panel.title()=="AI Description Model and Runtime"
    assert "models installed and ready" in page.tag_model_status.text()
    assert (
        page.manage_tag_components_button.parentWidget()
        is page.tag_model_panel
    )
    assert (
        page.manage_description_components_button.parentWidget()
        is page.joy_benchmark_panel
    )
    assert page.prepare_confirm_tags.text()=="Confirm Safe Tags During Prepare"
    assert page.prepare_descriptions.text()==(
        "Fill / Upgrade Descriptions During Prepare"
    )
    assert page.tag_defaults.title()=="Minimum Confidence to Suggest"
    assert page.description_defaults.title()=="AI Description Style and Generation"
    assert all(control.toolTip() for control in (
        page.use_wd,page.auto_run_wd,page.prepare_confirm_tags,
        page.prepare_confidence,page.prepare_votes,page.prepare_external_vote,
        page.use_joy,page.auto_run_joy,page.prepare_descriptions,
    ))

    page.prepare_confidence.setCurrentIndex(
        page.prepare_confidence.findData("permissive")
    )
    app.processEvents()
    assert page.prepare_votes.value()==1
    assert not page.prepare_external_vote.isChecked()
    assert page.prepare_confidence_warning.text()==(
        "⚠ One AI model may confirm Tags"
    )
    assert not page.prepare_confidence_warning.isHidden()

    page.prepare_votes.setValue(4); app.processEvents()
    assert page.prepare_confidence.currentData()=="custom"
    assert page.prepare_confidence_warning.isHidden()
    page.prepare_descriptions.setChecked(False)
    defaults_changed=Mock()
    page.preparation_defaults_changed.connect(defaults_changed)
    settings.save.reset_mock()

    assert page.save_ai() is True
    assert (
        settings.prepare_confidence_preset,
        settings.prepare_tag_vote_minimum,
        settings.prepare_external_evidence_vote,
        settings.prepare_confirm_safe_tags,
        settings.prepare_preferred_descriptions,
    )==saved_behavior
    settings.save.assert_called_once()
    defaults_changed.assert_called_once_with()

    page._arrange_ai_workflows(800)
    assert page.tag_workflow_layout.getItemPosition(
        page.tag_workflow_layout.indexOf(page.tag_changes)
    )[0]==1
    page._arrange_ai_workflows(1200)
    assert page.tag_workflow_layout.getItemPosition(
        page.tag_workflow_layout.indexOf(page.tag_changes)
    )[1]==1
    assert page.description_workflow_layout.getItemPosition(
        page.description_workflow_layout.indexOf(page.description_changes)
    )[1]==1
    assert page.tag_workflow_layout.columnStretch(0)==1
    assert page.tag_workflow_layout.columnStretch(1)==2
    assert page.description_workflow_layout.columnStretch(0)==1
    assert page.description_workflow_layout.columnStretch(1)==2


def test_main_window_refreshes_loaded_preparation_controls_only():
    from qt_app.main_window import TagManagerWindow

    ingest_controls=Mock(); dataset_controls=Mock()
    window=SimpleNamespace(
        ingest_page=SimpleNamespace(preparation_controls=ingest_controls),
        dataset_page=SimpleNamespace(preparation_controls=dataset_controls),
    )

    TagManagerWindow.refresh_preparation_defaults(window)

    ingest_controls.refresh_from_settings.assert_called_once_with()
    dataset_controls.refresh_from_settings.assert_called_once_with()


def test_main_window_refreshes_loaded_tag_presentations_after_knowledge_change():
    from qt_app.main_window import TagManagerWindow

    dataset=SimpleNamespace(
        categories=Mock(),refresh_system_knowledge=Mock(),
    )
    ingest=SimpleNamespace(
        categories=Mock(),refresh_system_knowledge=Mock(),
    )
    window=SimpleNamespace(
        state=SimpleNamespace(knowledge=Mock()),
        content_safety=SimpleNamespace(categories=Mock()),
        dataset_page=dataset,ingest_page=ingest,
        automation_page=SimpleNamespace(refresh=Mock()),
        _update_recommended=Mock(),
    )

    TagManagerWindow.knowledge_data_changed(window,invalidate_ratings=False)

    window.state.knowledge.load.assert_called_once_with()
    dataset.categories.load.assert_called_once_with()
    ingest.categories.load.assert_called_once_with()
    dataset.refresh_system_knowledge.assert_called_once_with()
    ingest.refresh_system_knowledge.assert_called_once_with()
    window.automation_page.refresh.assert_called_once_with()


def test_dataset_knowledge_refresh_reloads_review_center_conflict_choices(
    monkeypatch,
):
    import qt_app.dataset_page as dataset_module

    rule=SimpleNamespace(id="subject_count",label="",tags=["stale"])
    engine=SimpleNamespace(
        rules=[rule],effective_tags=lambda _rule:["solo","group"],
    )
    monkeypatch.setattr(
        dataset_module.ConflictRuleEngine,"load",lambda *_args,**_kwargs:engine,
    )
    combo=Mock(); combo.currentData.return_value="subject_count"; combo.findData.return_value=0
    page=SimpleNamespace(
        state=SimpleNamespace(knowledge=object()),conflict_rule=combo,
        current_record=None,current_path=None,
        workflow_states=SimpleNamespace(
            knowledge=None,categories=None,characters=None,
            context_fingerprint=lambda:"context-a",
        ),
        categories=object(),characters=object(),
        _readiness_context_fingerprint="context-a",
    )

    dataset_module.DatasetPage.refresh_system_knowledge(page)

    combo.clear.assert_called_once_with()
    combo.addItem.assert_called_once_with("solo, group","subject_count")
    combo.setCurrentIndex.assert_called_once_with(0)


def test_prepare_images_does_not_run_disabled_ai_kinds():
    from core import PreparationOptions,PreparationRunResult
    from qt_app.ingest_page import IngestPage

    settings=SimpleNamespace(
        suggest_wd_for_missing_tags=False,
        suggest_joycaption_for_missing_descriptions=False,
        ai_models_directory="models",joycaption_prompt="describe",
        joycaption_max_new_tokens=100,joycaption_min_new_tokens=0,
        joycaption_num_beams=1,joycaption_length_penalty=1.0,
        joycaption_do_sample=False,joycaption_temperature=.5,
        joycaption_top_k=0,joycaption_top_p=1.0,
        joycaption_repetition_penalty=1.0,joycaption_no_repeat_ngram_size=0,
        joycaption_gpu_index=0,wd_consensus_minimum=1,
        ingest_create_duplicate_fingerprints=False,
    )
    ai=Mock(); ai.work_units.return_value=0
    options=PreparationOptions(
        suggest_sdxl_tags=False,suggest_plain_language=False,
        apply_safe_facts=False,
    )
    fake=SimpleNamespace(
        settings=settings,state=SimpleNamespace(knowledge=None,ai=ai),
        selected_paths=lambda:[Path("sample.png")],
        preparation_paths=lambda:[Path("sample.png")],
        preparation_controls=SimpleNamespace(
            options=lambda:options,set_undo_available=Mock(),take_submitted_paths=lambda:None,
        ),
    )
    preparation=Mock()
    preparation.run.return_value=PreparationRunResult(images=1)
    captured={}
    def run(operation,label,paths,**_kwargs):
        captured.update(operation(paths,lambda *_args:None))
    fake._run_batch=run

    with patch("qt_app.ingest_page.ensure_capability",return_value=True) as ensure, \
         patch("qt_app.ingest_page.configured_wd_backends") as configured, \
         patch("qt_app.ingest_page.configured_plain_language_backend") as configured_plain, \
         patch("qt_app.ingest_page.UnifiedPreparationService",return_value=preparation):
        IngestPage.batch_prepare(fake)

    assert [call.args[2] for call in ensure.call_args_list]==["metadata"]
    configured.assert_not_called(); configured_plain.assert_not_called()
    ai.analyze_taggers.assert_not_called(); ai.analyze_batch.assert_not_called()
    assert captured["processed"]==1 and not captured["errors"]


def test_ai_workflow_preset_does_not_require_an_unavailable_model(setup_page):
    from core import WD_TAGGER_MODELS

    app,page,settings=setup_page
    for model_id,(_label,directory) in WD_TAGGER_MODELS.items():
        model_dir=Path(settings.ai_models_directory)/directory
        for name in ("model.onnx","selected_tags.csv"):
            path=model_dir/name
            if path.exists(): path.unlink()
    page._refresh_ai_availability(); app.processEvents(); settings.save.reset_mock()
    before=page._ai_control_values()
    saved_use_wd=settings.suggest_wd_for_missing_tags

    with patch("qt_app.pages.QMessageBox.warning") as warning:
        page.automation_mode.setCurrentIndex(page.automation_mode.findData("analyze"))
        app.processEvents()

    warning.assert_not_called(); settings.save.assert_not_called()
    assert page._ai_control_values()==before
    assert settings.suggest_wd_for_missing_tags==saved_use_wd
    assert "Unavailable in this proposal" in page.automation_preset_preview.text()
    assert "AI Tags cannot be enabled" in page.automation_preset_preview.text()

    page.apply_automation_preset_button.click(); app.processEvents()

    assert not page.use_wd.isChecked()
    assert not page.auto_run_wd.isChecked()
    assert not page.auto_merge_ai.isChecked()
    assert settings.suggest_wd_for_missing_tags==saved_use_wd
    settings.save.assert_not_called()
    assert not page.save_ai_button.isHidden() and page.save_ai_button.isEnabled()

    with patch("qt_app.pages.QMessageBox.warning") as warning:
        assert page.save_ai() is True
    warning.assert_not_called(); settings.save.assert_called_once()
    assert settings.suggest_wd_for_missing_tags==saved_use_wd
    assert settings.auto_run_wd_on_managed_images is False
    assert settings.auto_merge_ai_tags is False
    assert page.save_ai_button.isHidden()


def test_editor_ai_tag_actions_use_the_shared_run_dialog(tmp_path):
    from core import ImageAnnotation
    from qt_app.dataset_page import DatasetPage
    from qt_app.ingest_page import IngestPage

    image=tmp_path/"editor-ai.png"; image.write_bytes(b"synthetic")
    record=ImageRecord(image,auto_load=False); record.loaded=True
    record.annotation=ImageAnnotation(image.name)
    editor=SimpleNamespace(record=record)
    dataset=SimpleNamespace(current_record=None,_run_ai_dialog=Mock())
    DatasetPage.run_image_ai(dataset,"tags",editor)
    dataset._run_ai_dialog.assert_called_once_with(
        [image],preselect="tags",scope="active",active_image=image,editor=editor,
    )

    ingest=SimpleNamespace(current_record=None,_run_ai_dialog=Mock())
    IngestPage.run_wd(ingest,editor)
    ingest._run_ai_dialog.assert_called_once_with(
        [image],preselect="tags",scope="active",active_image=image,editor=editor,
    )


def test_dataset_description_action_uses_the_shared_run_dialog(tmp_path):
    from core import ImageAnnotation
    from qt_app.dataset_page import DatasetPage

    image=tmp_path/"description-ai.png"; image.write_bytes(b"synthetic")
    record=ImageRecord(image,auto_load=False); record.loaded=True
    record.annotation=ImageAnnotation(image.name)
    dataset=SimpleNamespace(current_record=record,_run_ai_dialog=Mock())
    DatasetPage.run_image_ai(dataset,"description")
    dataset._run_ai_dialog.assert_called_once_with(
        [image],preselect="description",scope="active",
        active_image=image,editor=None,
    )


def test_dataset_batch_ai_routes_force_and_scope_to_shared_dialog(tmp_path):
    from qt_app.dataset_page import DatasetPage

    paths=[tmp_path/"one.png",tmp_path/"two.png"]
    dataset=SimpleNamespace(_run_ai_dialog=Mock())
    DatasetPage.run_batch_ai(dataset,"tags",paths,force_override=True)
    dataset._run_ai_dialog.assert_called_once_with(
        paths,preselect="tags",force=True,scope="selection",
    )


def test_dataset_batch_ai_invalidates_only_touched_images_and_publishes_refresh(
    tmp_path,
):
    from qt_app.dataset_page import DatasetPage

    paths=[tmp_path/"one.png",tmp_path/"two.png"]
    untouched=tmp_path/"untouched.png"
    events=Mock()
    dataset=SimpleNamespace(
        _ai_batch_paths=list(paths),
        _readiness_cache={
            paths[0]:("old","first"),
            paths[1]:("old","second"),
            untouched:("current","untouched"),
        },
        _invalidate_inspection_cache=Mock(),
        render_page=Mock(),
        state=SimpleNamespace(events=events),
    )

    refreshed=DatasetPage._refresh_ai_batch_paths(dataset)

    assert refreshed==tuple(paths)
    assert dataset._ai_batch_paths==[]
    assert set(dataset._readiness_cache)=={untouched}
    assert dataset._invalidate_inspection_cache.call_args_list==[
        ((paths[0],),{}),
        ((paths[1],),{}),
    ]
    dataset.render_page.assert_called_once_with()
    events.publish.assert_called_once_with(
        "image_data_changed",
        images=tuple(str(path) for path in paths),
        source="batch_ai",
    )


def test_dataset_shared_ai_dialog_refreshes_touched_paths_after_close(tmp_path):
    from core import PreparationRunResult
    from qt_app.dataset_page import DatasetPage

    paths=[tmp_path/"one.png",tmp_path/"two.png"]
    dialog=SimpleNamespace(
        exec=Mock(),result_data=PreparationRunResult(images=2),
        review_requested=False,images_changed=SimpleNamespace(connect=Mock()),
    )
    dataset=SimpleNamespace(
        _preparation_task=None,state=Mock(),settings=Mock(),pool=Mock(),
        _ai_batch_paths=[],_refresh_ai_batch_paths=Mock(),header=Mock(),
        current_record=None,_active_editor=None,
    )
    with patch("qt_app.dataset_page.RunAIDialog",return_value=dialog):
        DatasetPage._run_ai_dialog(dataset,paths)

    assert dataset._ai_batch_paths==paths
    dataset._refresh_ai_batch_paths.assert_called_once_with()
    dialog.exec.assert_called_once_with()


def test_cancelable_progress_worker_reports_interrupted_work_as_cancelled():
    from qt_app.workers import CancelableProgressCallTask

    def operation(_progress,_should_cancel):
        raise InterruptedError("cancelled safely")

    task=CancelableProgressCallTask(operation); cancelled=[]; failed=[]
    task.signals.cancelled.connect(lambda:cancelled.append(True))
    task.signals.failed.connect(failed.append)

    task.run()

    assert cancelled==[True]
    assert failed==[]


def test_editor_shared_ai_dialog_restores_editor_after_close_without_result(tmp_path):
    from qt_app.dataset_page import DatasetPage

    image=tmp_path/"editor-ai.png"; image.write_bytes(b"synthetic")
    editor=Mock()
    dialog=SimpleNamespace(
        exec=Mock(),result_data=None,review_requested=False,
        images_changed=SimpleNamespace(connect=Mock()),
    )
    dataset=SimpleNamespace(
        _preparation_task=None,state=Mock(),settings=Mock(),pool=Mock(),
        _ai_batch_paths=[],_refresh_ai_batch_paths=Mock(),header=Mock(),
        current_record=None,_active_editor=editor,
    )
    with patch("qt_app.dataset_page.RunAIDialog",return_value=dialog):
        DatasetPage._run_ai_dialog(
            dataset,[image],scope="active",active_image=image,editor=editor,
        )
    editor.ai_failed.assert_called_once_with()


def test_ingest_shutdown_requests_cancellation_for_active_batch():
    from qt_app.ingest_page import IngestPage

    batch=Mock()
    ingest=SimpleNamespace(
        _shutdown_requested=False,_batch_task=batch,
        state=SimpleNamespace(request_long_operation_cancel=Mock()),
    )

    assert IngestPage.request_background_shutdown(ingest)
    assert ingest._shutdown_requested
    batch.cancel.assert_called_once_with()
    ingest.state.request_long_operation_cancel.assert_called_once_with("ingest")


def test_dataset_shutdown_requests_cancellation_for_active_preparation():
    from qt_app.dataset_page import DatasetPage

    task=Mock()
    dataset=SimpleNamespace(
        _shutdown_requested=False,_preparation_task=task,
        state=SimpleNamespace(request_long_operation_cancel=Mock()),
    )

    assert DatasetPage.request_background_shutdown(dataset)
    assert dataset._shutdown_requested
    task.cancel.assert_called_once_with()
    dataset.state.request_long_operation_cancel.assert_called_once_with("dataset")


def test_dataset_shutdown_requests_cancellation_for_every_active_local_task():
    from qt_app.dataset_page import DatasetPage

    preparation=SimpleNamespace(
        signals=SimpleNamespace(cancelled=object()),cancel=Mock(),
    )
    filtering=SimpleNamespace(
        signals=SimpleNamespace(cancelled=object()),cancel=Mock(),
    )
    state=SimpleNamespace(request_long_operation_cancel=Mock())
    dataset=SimpleNamespace(
        _shutdown_requested=False,
        _preparation_task=preparation,
        _filter_state_task=filtering,
        state=state,
    )

    assert DatasetPage.request_background_shutdown(dataset)
    preparation.cancel.assert_called_once_with()
    filtering.cancel.assert_called_once_with()
    assert state.request_long_operation_cancel.call_count==2


def test_dataset_shutdown_delegates_to_every_active_child_workflow():
    from qt_app.dataset_page import DatasetPage

    training=SimpleNamespace(
        has_active_background_work=Mock(return_value=True),
        request_background_shutdown=Mock(return_value=True),
    )
    correction=SimpleNamespace(
        has_active_background_work=Mock(return_value=True),
        request_background_shutdown=Mock(return_value=True),
    )
    dataset=SimpleNamespace(
        _shutdown_requested=False,
        image_identity_correction=correction,
        training_caption_projection=training,
    )

    assert DatasetPage.request_background_shutdown(dataset)
    assert dataset._shutdown_requested
    correction.request_background_shutdown.assert_called_once_with()
    training.request_background_shutdown.assert_called_once_with()


def test_main_window_waits_for_ingest_cleanup_before_closing():
    from qt_app.main_window import TagManagerWindow

    ingest=SimpleNamespace(
        has_active_background_work=Mock(return_value=True),
        request_background_shutdown=Mock(return_value=True),
        background_work_finished=Mock(),
    )
    status=Mock(); event=Mock()
    window=SimpleNamespace(
        ingest_page=ingest,_close_after_ingest=False,
        statusBar=Mock(return_value=status),close=Mock(),
    )

    TagManagerWindow.closeEvent(window,event)

    ingest.request_background_shutdown.assert_called_once_with()
    ingest.background_work_finished.connect.assert_called_once_with(window.close)
    status.showMessage.assert_called_once()
    event.ignore.assert_called_once_with()


def test_main_window_waits_for_system_knowledge_write_before_closing():
    from qt_app.main_window import TagManagerWindow

    knowledge=SimpleNamespace(
        confirm_discard_order_changes=Mock(return_value=True),
        has_active_background_work=Mock(return_value=True),
        request_background_shutdown=Mock(return_value=True),
        background_work_finished=Mock(),
    )
    status=Mock(); event=Mock()
    window=SimpleNamespace(
        knowledge_page=knowledge,_close_after_knowledge=False,
        statusBar=Mock(return_value=status),close=Mock(),
    )

    TagManagerWindow.closeEvent(window,event)

    knowledge.request_background_shutdown.assert_called_once_with()
    knowledge.background_work_finished.connect.assert_called_once_with(window.close)
    status.showMessage.assert_called_once()
    event.ignore.assert_called_once_with()


def test_main_window_uses_close_specific_setup_confirmation():
    from qt_app.main_window import TagManagerWindow

    setup=SimpleNamespace(
        has_unsaved_changes=Mock(return_value=True),
        confirm_leave=Mock(return_value=False),
    )
    event=Mock()
    window=SimpleNamespace(
        setup_page=setup,_close_with_unsaved_confirmed=False,
    )

    TagManagerWindow.closeEvent(window,event)

    setup.confirm_leave.assert_called_once_with(for_close=True)
    event.ignore.assert_called_once_with()


def test_main_window_continues_to_original_page_only_after_setup_decision():
    from qt_app.main_window import TagManagerWindow
    from PySide6.QtCore import QSignalBlocker

    setup=SimpleNamespace(confirm_leave=Mock(side_effect=[False,True]))
    stack=SimpleNamespace(
        currentIndex=Mock(return_value=6),
        setCurrentIndex=Mock(),
    )
    navigation=Mock()
    window=SimpleNamespace(
        stack=stack,setup_page=setup,navigation=navigation,
        _ensure_page=Mock(),ui_test=True,
    )

    with patch("qt_app.main_window.QSignalBlocker",return_value=Mock(spec=QSignalBlocker)):
        TagManagerWindow.change_page(window,3)
    stack.setCurrentIndex.assert_not_called()

    TagManagerWindow.change_page(window,3)
    window._ensure_page.assert_called_once_with(3)
    assert stack.setCurrentIndex.call_args_list==[call(3),call(3)]


def test_lazy_page_placeholder_names_the_workspace_while_qt_tree_is_built(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication,QLabel,QProgressBar
    from qt_app.main_window import _PageLoadingPlaceholder

    app=QApplication.instance() or QApplication([])
    placeholder=_PageLoadingPlaceholder("Tag Encyclopedia")

    assert any(
        label.text()=="Opening Tag Encyclopedia…"
        for label in placeholder.findChildren(QLabel)
    )
    progress=placeholder.findChild(QProgressBar)
    assert progress is not None and progress.minimum()==0 and progress.maximum()==0
    assert progress.accessibleName()=="Tag Encyclopedia loading progress"
    placeholder.close(); app.processEvents()


def test_startup_ingest_refresh_does_not_construct_an_unopened_page(tmp_path):
    from qt_app.main_window import TagManagerWindow

    window=SimpleNamespace(
        _startup_ingest_refresh_pending=True,
        settings=SimpleNamespace(ingest_directory=str(tmp_path)),
        _ensure_page=Mock(),
    )

    TagManagerWindow._start_ingest_refresh_once(window)

    assert window._startup_ingest_refresh_pending is False
    window._ensure_page.assert_not_called()


def test_startup_derived_refresh_waits_for_vocabulary_discovery():
    from qt_app.main_window import TagManagerWindow

    derived=SimpleNamespace(request=Mock())
    retry=Mock()
    window=SimpleNamespace(
        _startup_derived_refresh_scheduled=False,
        _start_startup_derived_refresh=retry,
        _pending_startup_derived_paths={Path("one.png")},
        _vocabulary_task=object(),
        state=SimpleNamespace(
            jobs=SimpleNamespace(shutting_down=False),derived_refresh=derived,
        ),
    )

    with patch("qt_app.main_window.QTimer.singleShot") as single_shot:
        TagManagerWindow._start_startup_derived_refresh(window)

    assert window._startup_derived_refresh_scheduled is True
    assert window._pending_startup_derived_paths=={Path("one.png")}
    derived.request.assert_not_called()
    single_shot.assert_called_once_with(
        2000,retry,
    )


def test_main_window_waits_for_dataset_ai_cleanup_before_closing():
    from qt_app.main_window import TagManagerWindow

    ingest=SimpleNamespace(has_active_background_work=Mock(return_value=False))
    dataset=SimpleNamespace(
        has_active_background_work=Mock(return_value=True),
        request_background_shutdown=Mock(return_value=True),
        background_work_finished=Mock(),
    )
    status=Mock(); event=Mock()
    window=SimpleNamespace(
        ingest_page=ingest,dataset_page=dataset,
        _close_after_ingest=False,_close_after_dataset=False,
        statusBar=Mock(return_value=status),close=Mock(),
    )

    TagManagerWindow.closeEvent(window,event)

    dataset.request_background_shutdown.assert_called_once_with()
    dataset.background_work_finished.connect.assert_called_once_with(window.close)
    status.showMessage.assert_called_once()
    event.ignore.assert_called_once_with()


def test_main_window_waits_for_automation_cleanup_before_closing():
    from qt_app.main_window import TagManagerWindow

    ingest=SimpleNamespace(has_active_background_work=Mock(return_value=False))
    dataset=SimpleNamespace(has_active_background_work=Mock(return_value=False))
    automation=SimpleNamespace(
        has_active_background_work=Mock(return_value=True),
        request_background_shutdown=Mock(return_value=True),
        background_work_finished=Mock(),
    )
    status=Mock(); event=Mock()
    window=SimpleNamespace(
        ingest_page=ingest,dataset_page=dataset,automation_page=automation,
        _close_after_ingest=False,_close_after_dataset=False,
        _close_after_automation=False,
        statusBar=Mock(return_value=status),close=Mock(),
    )

    TagManagerWindow.closeEvent(window,event)

    automation.request_background_shutdown.assert_called_once_with()
    automation.background_work_finished.connect.assert_called_once_with(window.close)
    status.showMessage.assert_called_once()
    event.ignore.assert_called_once_with()


def test_app_state_shutdown_routes_to_shared_background_coordinator():
    from core import AppState

    jobs=Mock()
    runtimes=Mock()
    state=SimpleNamespace(jobs=jobs,ai_runtimes=runtimes)

    assert AppState.shutdown_background_jobs(
        state,wait=True,timeout=0.25,
    ) is jobs.shutdown.return_value
    jobs.shutdown.assert_called_once_with(wait=True,timeout=0.25)
    runtimes.shutdown.assert_called_once_with(wait=True)


def test_main_window_final_close_stops_new_coordinator_work(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    monkeypatch.setenv("TAG_MANAGER_UI_TEST","1")
    from PySide6.QtWidgets import QApplication
    from qt_app.main_window import TagManagerWindow

    app=QApplication.instance() or QApplication([])
    window=TagManagerWindow()
    shutdown=Mock(return_value=True)
    window.state.shutdown_background_jobs=shutdown

    window.close(); app.processEvents()

    shutdown.assert_called_once_with(wait=True,timeout=2.0)


def test_ingest_keeps_output_health_separate_from_completeness():
    from core import ImageWorkflowScoreComponent,ImageWorkflowScoreIssue,ImageWorkflowState
    from qt_app.ingest_page import IngestPage

    workflow=ImageWorkflowState(
        "incomplete","orange","Image Knowledge incomplete","generic detail",69,False,
        score_components=(
            ImageWorkflowScoreComponent("authoritative_record",52,70),
            ImageWorkflowScoreComponent("review_resolution",17,30),
        ),
        score_issues=(
            ImageWorkflowScoreIssue(
                "missing_description","No useful plain-language sentence",10.5,
                "authoritative_record","Write a concrete description of visible facts.",
            ),
        ),
        next_image_knowledge_action="Write a concrete description of visible facts.",
        training_export_health_state="missing",
        training_export_health_label="Missing",
        training_export_profile_id="collectigen.sdxl.tags-and-descriptions",
    )

    text=IngestPage._workflow_recommendation(workflow)

    assert "Image Knowledge completeness: 69/100." in text
    assert "Confirmed Image Knowledge 52/70" in text
    assert "No useful plain-language sentence (−10.5 points)" in text
    assert "<b>Why it needs attention</b>" in text
    assert "<ul>" in text
    assert "<b>Next step</b>" in text
    assert "Write a concrete description of visible facts." in text
    assert "<b>Training Export Health</b>" in text
    assert "collectigen.sdxl.tags-and-descriptions: Missing." in text
    assert "does not lower Image Knowledge completeness" in text
    assert "Metadata" not in text


def test_dataset_inspector_names_three_independent_health_states(tmp_path):
    from core import DEFAULT_EXPORT_PROFILE,ImageRecord
    from qt_app.dataset_page import DatasetPage

    image=tmp_path/"sample.png"; image.write_bytes(b"synthetic")
    record=ImageRecord(image)
    record.annotation.sdxl_tags=[
        "general","1girl","solo","blue hair","green eyes","long hair",
        "black coat","standing","looking down","indoors","window","night",
        "city lights","blue lighting","anime","smile","upper body","portrait",
    ]
    record.annotation.global_tags={"rating":["general"],"subject_count":["1girl","solo"]}
    record.annotation.scene={
        "action":["standing"],"setting":["indoors","window","night"],
        "style":["anime","blue lighting"],
    }
    record.annotation.plain_language=[
        "A woman with blue hair stands beside a window at night.",
        "She wears a black coat beneath blue city lighting.",
        "The portrait shows her looking down with a quiet smile.",
        "The indoor scene includes distant city lights.",
    ]
    record.annotation.review_status="reviewed"
    record.modified=True; record.save_sidecar(force=True)
    page=SimpleNamespace(
        characters=None,
        state=SimpleNamespace(knowledge=None),
        categories=None,
        conflicts=SimpleNamespace(evaluate=lambda _record:[]),
    )

    preview,issues,actions=DatasetPage._build_training_details(
        page,image,(),DEFAULT_EXPORT_PROFILE,
    )

    assert "Training Export Health: Missing" in preview
    assert preview.profile_name==DEFAULT_EXPORT_PROFILE.name
    assert preview.profile_id==DEFAULT_EXPORT_PROFILE.profile_id
    assert preview.decision_count==sum(preview.counts.values())
    assert "EMITTED" in preview.decisions
    assert "Image Knowledge completeness:" in issues
    assert "Training Export Health" in issues
    assert "Metadata Backup Health" in issues
    assert issues.count("does not lower Image Knowledge completeness")==2
    assert {item["group"] for item in actions}=={
        "Training Export","Metadata Backup",
    }


def test_dataset_training_inspector_collapses_auditable_projection_details(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from qt_app.dataset_page import _TrainingInspectorWidget,_TrainingProjectionDetails

    app=QApplication.instance() or QApplication([])
    details=_TrainingProjectionDetails(
        "Example profile v2\n\nProjection decisions\nEMITTED • tag",
        profile_name="Example profile",profile_version=2,
        profile_id="example.profile",counts={
            "emitted":2,"combined":1,"omitted":1,
        },decisions="EMITTED • tag\nCOMBINED • broad tag",
        health_label="Missing",health_detail="No verified TXT exists.",
    )
    widget=_TrainingInspectorWidget()
    try:
        widget.set_projection(details)

        assert widget.profile.text()=="Example profile v2"
        assert widget.counts.text()=="2 emitted • 1 combined • 1 omitted"
        assert widget.health.text()=="Training Export Health: Missing"
        assert widget.health.toolTip()=="No verified TXT exists."
        assert widget.profile.toolTip()=="Projection profile ID: example.profile"
        assert widget.decisions_toggle.text()=="Show 4 Projection Decisions"
        assert widget.decisions.isHidden()
        assert "EMITTED • tag" in widget.toPlainText()

        widget.decisions_toggle.click(); app.processEvents()

        assert not widget.decisions.isHidden()
        assert widget.decisions_toggle.text()=="Hide Projection Decisions"
        assert widget.decisions.toPlainText()==details.decisions
        assert "4 projection decisions" in widget.decisions.accessibleDescription()

        widget.setPlainText("Calculating the training preview in the background…")
        assert widget.summary_card.isHidden()
        assert widget.decisions_toggle.isHidden()
        assert widget.state.text().startswith("Calculating")
    finally:
        widget.close(); app.processEvents()


def test_dataset_issue_actions_prioritize_and_clear_exact_canonical_conflict(tmp_path):
    from core import DEFAULT_EXPORT_PROFILE,ImageRecord
    from core.conflict_rules import ConflictRuleEngine
    from core.paths import DEFAULTS_DIR
    from qt_app.dataset_page import DatasetPage

    image=tmp_path/"conflict.png"; image.write_bytes(b"synthetic")
    record=ImageRecord(image)
    record.annotation.sdxl_tags=["general","1girl","solo","short hair","absurdly long hair"]
    record.annotation.review_status="reviewed"
    record.modified=True; record.save_sidecar(force=True)
    page=SimpleNamespace(
        characters=None,state=SimpleNamespace(knowledge=None),categories=None,
        conflicts=ConflictRuleEngine.load(DEFAULTS_DIR/"conflicts.json"),
    )

    _preview,_issues,actions=DatasetPage._build_training_details(
        page,image,(),DEFAULT_EXPORT_PROFILE,
    )

    assert actions[0]["action_id"]=="review_conflict:hair_length_same_character"
    assert "short hair" in actions[0]["title"]
    assert "absurdly long hair" in actions[0]["title"]

    record.annotation.source["accepted_conflict_rules"]=[
        "hair_length_same_character"
    ]
    record.modified=True; record.save_sidecar(force=True)
    _preview,_issues,accepted_actions=DatasetPage._build_training_details(
        page,image,(),DEFAULT_EXPORT_PROFILE,
    )
    assert not any(
        item["action_id"]=="review_conflict:hair_length_same_character"
        for item in accepted_actions
    )


def test_dataset_issue_actions_are_grouped_accessible_and_review_all_starts_first(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication,QGroupBox,QLabel,QPushButton,QVBoxLayout,QWidget
    from qt_app.dataset_page import DatasetPage

    app=QApplication.instance() or QApplication([])
    host=QWidget(); actions_widget=QWidget(host); layout=QVBoxLayout(actions_widget)
    summary=QLabel(); review_all=QPushButton()
    layout.addWidget(summary); layout.addWidget(review_all)
    page=SimpleNamespace(
        issue_actions=actions_widget,issue_actions_layout=layout,
        issue_action_summary=summary,review_all_issues_button=review_all,
        _issue_action_rows=[],_issue_action_buttons=[],_run_issue_action=Mock(),
    )
    try:
        DatasetPage._render_issue_actions(page,(
            {
                "group":"Image Knowledge","title":"Conflicting Tags",
                "detail":"short hair and long hair","action_id":"review_conflict:hair",
                "action_label":"Review Conflict…",
            },
            {
                "group":"Metadata Backup","title":"Backup missing",
                "detail":"No verified backup exists","action_id":"backup_metadata",
                "action_label":"Back Up Tags to Metadata…",
            },
        ))

        assert [row.title() for row in page._issue_action_rows]==[
            "Image Knowledge","Metadata Backup",
        ]
        assert "2 actionable issues" in summary.text()
        assert "Review All Issues" in review_all.text()
        assert all(button.accessibleName() for button in page._issue_action_buttons)

        DatasetPage.review_all_issues(page)
        page._run_issue_action.assert_called_once_with("review_conflict:hair")
    finally:
        host.close(); app.processEvents()


def test_dataset_issue_actions_route_to_existing_canonical_workflows(monkeypatch,tmp_path):
    from qt_app.dataset_page import DatasetPage

    image=tmp_path/"sample.png"
    record=SimpleNamespace(image_path=image)
    capability=Mock(return_value=True)
    monkeypatch.setattr("qt_app.dataset_page.ensure_capability",capability)
    page=SimpleNamespace(
        current_path=image,current_record=record,settings=Mock(),open_data_editor=Mock(),
        _export_training_captions=Mock(),_populate_training_details=Mock(),
        sync_selected_data=Mock(),browse_problems=Mock(),
        _review_current_conflict=Mock(),inspect_image=Mock(),
        _reassess_current_issue_state=Mock(),
    )

    DatasetPage._run_issue_action(page,"edit_image_data")
    DatasetPage._run_issue_action(page,"export_training_txt")
    DatasetPage._run_issue_action(page,"backup_metadata")
    DatasetPage._run_issue_action(page,"setup_metadata")
    DatasetPage._run_issue_action(page,"review_problems")
    DatasetPage._run_issue_action(page,"review_conflict:hair_length_same_character")

    page.open_data_editor.assert_called_once_with()
    page._export_training_captions.assert_called_once_with([image])
    page.sync_selected_data.assert_called_once_with(
        [image],preferred_targets=("metadata",),
    )
    capability.assert_called_once_with(
        page,page.settings,"metadata","Backing up confirmed Tags to Metadata",
    )
    page.browse_problems.assert_called_once_with()
    page._review_current_conflict.assert_called_once_with(
        "hair_length_same_character"
    )
    assert page._reassess_current_issue_state.call_count==3


def test_dataset_conflict_action_hands_exact_image_to_review_center(tmp_path):
    from core.conflict_rules import ConflictRule
    from qt_app.dataset_page import DatasetPage

    image=tmp_path/"sample.png"
    emitted=Mock()
    rule=ConflictRule(
        "legacy-rating",[],relationship_id="rating.contrary",
    )
    page=SimpleNamespace(
        current_record=SimpleNamespace(image_path=image),
        conflicts=SimpleNamespace(rules=[rule]),
        open_automation=SimpleNamespace(emit=emitted),
        _populate_training_details=Mock(),
    )

    DatasetPage._review_current_conflict(page,"legacy-rating")

    emitted.assert_called_once_with(
        "review.conflicts.guided_checks",
        {
            "image":str(image),
            "rule_id":"legacy-rating",
            "relationship_id":"rating.contrary",
            "origin":"dataset_inspector",
        },
    )
    page._populate_training_details.assert_not_called()


def test_dataset_conflict_batch_hands_library_scope_to_review_center(tmp_path):
    from core.conflict_rules import ConflictRule
    from qt_app.dataset_page import DatasetPage

    emitted=Mock()
    rule=ConflictRule(
        "legacy-rating",[],relationship_id="rating.contrary",
    )
    page=SimpleNamespace(
        dataset=SimpleNamespace(roots=[tmp_path]),
        batch_kind=SimpleNamespace(currentIndex=lambda:2),
        conflict_rule=SimpleNamespace(currentData=lambda:"legacy-rating"),
        conflicts=SimpleNamespace(rules=[rule]),
        open_automation=SimpleNamespace(emit=emitted),
    )

    DatasetPage.start_batch_review(page)

    emitted.assert_called_once_with(
        "review.conflicts.guided_checks",
        {
            "rule_id":"legacy-rating",
            "relationship_id":"rating.contrary",
            "origin":"dataset_batch",
            "scope_kind":"library",
        },
    )


def test_dataset_conflict_handoff_hides_irrelevant_focused_review_filters():
    from qt_app.dataset_page import DatasetPage

    page=SimpleNamespace(
        batch_target=Mock(),conflict_rule=Mock(),ignore_memory=Mock(),
        batch_required=Mock(),batch_excluded=Mock(),
    )

    DatasetPage._batch_kind_changed(page,2)

    page.batch_target.setVisible.assert_called_once_with(False)
    page.conflict_rule.setVisible.assert_called_once_with(True)
    page.ignore_memory.setVisible.assert_called_once_with(False)
    page.batch_required.setVisible.assert_called_once_with(False)
    page.batch_excluded.setVisible.assert_called_once_with(False)


def test_dataset_assessment_failure_is_actionable_without_raw_error_as_primary_copy(monkeypatch,tmp_path):
    from qt_app.dataset_page import DatasetPage

    image=tmp_path/"sample.png"; renderer=Mock()
    monkeypatch.setattr(DatasetPage,"_render_issue_actions",renderer)
    page=SimpleNamespace(
        _inspection_generation=3,current_path=image,_inspection_task=object(),
        _inspection_details_path=None,_inspection_error="",
        training_preview=Mock(),issue_details=Mock(),
    )

    DatasetPage._training_details_failed(
        page,str(image),3,"controlled technical failure",
    )

    assert page.training_preview.setPlainText.call_args.args[0].startswith(
        "Assessment unavailable"
    )
    message=page.issue_details.setPlainText.call_args.args[0]
    assert message.startswith("Assessment unavailable")
    assert "no Image Knowledge" in message
    assert "Technical details\ncontrolled technical failure" in message
    action=renderer.call_args.args[1][0]
    assert action["action_id"]=="retry_assessment"


def test_dataset_new_image_details_reset_tab_scroll_without_changing_selected_tab(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication,QTextEdit
    from qt_app.dataset_page import DatasetPage

    app=QApplication.instance() or QApplication([])
    image=tmp_path/"sample.png"; training=QTextEdit(); issues=QTextEdit()
    training.setPlainText("old\n"*200); issues.setPlainText("old\n"*200)
    training.resize(300,120); issues.resize(300,120); training.show(); issues.show(); app.processEvents()
    training.verticalScrollBar().setValue(training.verticalScrollBar().maximum())
    issues.verticalScrollBar().setValue(issues.verticalScrollBar().maximum())
    page=SimpleNamespace(
        _inspection_detail_cache={},_inspection_generation=4,current_path=image,
        _inspection_task=object(),_inspection_details_path=None,_inspection_error="",
        training_preview=training,issue_details=issues,tabs=Mock(),
    )
    try:
        DatasetPage._training_details_ready(
            page,("new training","new issues",[]),str(image),4,("current",),
        )

        assert training.verticalScrollBar().value()==0
        assert issues.verticalScrollBar().value()==0
        page.tabs.setCurrentWidget.assert_not_called()
    finally:
        training.close(); issues.close(); app.processEvents()


def test_setup_long_work_reserves_the_shared_activity_slot(setup_page):
    _app,page,_settings=setup_page
    state=Mock(); state.begin_long_operation.return_value=(True,""); page.state=state
    assert page._begin_operation("setup_benchmark","Benchmarking")
    page._finish_operation("setup_benchmark")
    state.begin_long_operation.assert_called_once_with("setup_benchmark","Benchmarking")
    state.finish_long_operation.assert_called_once_with("setup_benchmark")


def test_ui_test_path_overrides_require_the_explicit_visual_test_guard(monkeypatch,tmp_path):
    from core.paths import _pytest_path,_ui_test_path

    fallback=tmp_path/"production"
    override=tmp_path/"isolated"
    monkeypatch.setenv("TAG_MANAGER_UI_TEST_USER_DATA_DIR",str(override))
    monkeypatch.delenv("TAG_MANAGER_UI_TEST",raising=False)
    assert _ui_test_path("TAG_MANAGER_UI_TEST_USER_DATA_DIR",fallback)==fallback

    monkeypatch.setenv("TAG_MANAGER_UI_TEST","1")
    assert _ui_test_path("TAG_MANAGER_UI_TEST_USER_DATA_DIR",fallback)==override.resolve()

    monkeypatch.setenv("TAG_MANAGER_PYTEST_USER_DATA_DIR",str(override))
    monkeypatch.delenv("TAG_MANAGER_PYTEST",raising=False)
    assert _pytest_path("TAG_MANAGER_PYTEST_USER_DATA_DIR",fallback)==fallback

    monkeypatch.setenv("TAG_MANAGER_PYTEST","1")
    assert _pytest_path("TAG_MANAGER_PYTEST_USER_DATA_DIR",fallback)==override.resolve()


def test_image_editor_displays_friendly_category_paths(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtCore import QPoint,QPointF,Qt
    from PySide6.QtGui import QDropEvent
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication,QGroupBox
    from core import CharacterDatabase,TagDatabase
    import qt_app.image_data_editor as editor_module
    from qt_app.tag_editor import TagChoiceChip

    app=QApplication.instance() or QApplication([])
    monkeypatch.setattr(editor_module,"CATEGORIES_PATH",tmp_path/"categories.json")
    image=tmp_path/"sample.png"; image.write_bytes(b"not a rendered preview")
    record=ImageRecord(image); record.annotation.sdxl_tags=["blue eyes"]
    record.annotation.source["character_type"]="Generated / random character"
    knowledge=TagDatabase(tmp_path/"tags.json")
    knowledge.add_known_tag("blue eyes",category="appearance_body")
    knowledge.add_known_tag("smile",category="expression")
    characters=CharacterDatabase(tmp_path/"characters"); characters.load()
    editor=editor_module.ImageDataEditor(
        record,knowledge=knowledge,characters=characters,allow_ai=False,
    )
    editor.show(); app.processEvents()
    try:
        assert editor.tag_palette.availability.currentData()=="all"
        smile=next(
            chip for chip in editor.tag_palette._buttons
            if chip.value=="smile"
        )
        mime=smile._drag_mime_data()
        drop=QDropEvent(
            QPointF(4,4),Qt.MoveAction,mime,
            Qt.LeftButton,Qt.NoModifier,
        )
        editor.tag_chips.dropEvent(drop); app.processEvents()
        assert drop.isAccepted()
        assert "smile" in editor.current_tags
        assert not [
            button for button in editor.tag_palette.container.findChildren(
                TagChoiceChip
            ) if button.value=="blue eyes"
        ]
        palette_buttons=[button for button in editor.tag_palette.container.findChildren(TagChoiceChip) if button.value=="blue eyes"]
        assert palette_buttons==[]
        assert "Category: Appearance → Body" in editor.tag_chips._chips[0].toolTip()
        assert {
            chip.value for chip in editor.tag_chips._chips
        }=={"blue eyes","smile"}
        assert editor.tag_chips._chips[0].remove_button.isVisible()
        assert editor.tag_chips._chips[0].accessibleName().startswith("Confirmed SDXL Tag blue eyes")
        assert editor.tag_activity_tabs.isAncestorOf(editor.tag_palette)
        assert [editor.tabs.tabText(index) for index in range(editor.tabs.count())]==[
            "Image Knowledge","Descriptions","Characters","Ignored","Metadata",
        ]
        assert not hasattr(editor,"objects_tab")
        assert not hasattr(editor,"object_assignment")
        assert [
            editor.tag_activity_tabs.tabText(index)
            for index in range(editor.tag_activity_tabs.count())
        ]==["Review Pending","Add Tags"]
        assert editor.tag_activity_tabs.accessibleName()==(
            "Image Knowledge secondary workspaces"
        )
        assert editor.image_data_tab.isAncestorOf(editor.pending_tags_group)
        assert editor.description_tab.isAncestorOf(
            editor.pending_descriptions_group
        )
        assert editor.image_data_tab.isAncestorOf(editor.tag_palette)
        assert editor.create_tag_button.text()=="Create New Tag\u2026"
        assert editor.add_exact_tags_button.text()=="Paste Tag List\u2026"
        assert editor.new_tag_panel.isHidden()
        assert "reusable System Knowledge" in editor.create_tag_button.toolTip()
        assert "Paste comma-separated SDXL Tags" in editor.add_exact_tags_button.toolTip()
        assert editor.new_tag.accessibleName()==(
            "Paste a comma-separated list or add one exact SDXL Tag"
        )
        for button in (
            editor.create_tag_button,
            editor.add_exact_tags_button,
            editor.undo_tag_button,
        ):
            button_rect=button.rect().translated(
                button.mapTo(editor,QPoint(0,0))
            )
            assert editor.rect().contains(button_rect)
        assert [group.title() for group in editor.image_data_tab.findChildren(QGroupBox)].count("Add SDXL Tags")==1
        assert editor.description_tab.isAncestorOf(editor.prose)
        assert editor.character_tab.isAncestorOf(editor.character_facts)
        assert not editor.character_facts.isVisible()
        assert editor.character_empty.text().startswith("No confirmed Character Identity")
        assert not hasattr(editor,"character_type")
        assert not hasattr(editor,"known_character")
        assert not hasattr(editor,"outfit")
        editor.tabs.setCurrentWidget(editor.image_data_tab); app.processEvents()
        assert editor.confirmed_tags_group.isVisible()
        assert editor.pending_tags_group.isVisible()
        assert not editor.tag_palette.isVisible()
        editor.tag_activity_tabs.setCurrentWidget(editor.available_tags_group)
        app.processEvents()
        assert editor.tag_palette.isVisible()
        assert editor.confirmed_tags_group.isVisible()
        assert editor.tag_workspace_splitter.orientation()==Qt.Vertical
        assert not editor.tag_workspace_splitter.childrenCollapsible()
        assert editor.confirmed_tags_scroll.minimumHeight()>=190
        assert editor.tag_activity_tabs.minimumHeight()>=170
        assert all(size>0 for size in editor.tag_workspace_splitter.sizes())
        editor.tag_palette.availability.setCurrentIndex(
            editor.tag_palette.availability.findData("all")
        )
        editor.tag_palette.search.setText("blue eyes")
        QTest.qWait(200); app.processEvents()
        assert "Already on This Image" in editor.tag_palette.query_outcome.text()
        editor.tag_palette.query_outcome_action.click()
        app.processEvents()
        assert editor.tag_chips.index_of("blue eyes")>=0
        editor.tag_palette.search.setText("smile")
        editor.tag_activity_tabs.setCurrentWidget(editor.pending_tags_page)
        app.processEvents()
        assert editor.tag_palette.search.text()=="smile"
    finally:
        editor._confirm_discard=lambda:True
        editor.close(); app.processEvents()


def test_image_editor_ai_refresh_reconciles_confirmed_data_and_save_baseline(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from core import CharacterDatabase,ImageRecord,TagDatabase
    import qt_app.image_data_editor as editor_module

    app=QApplication.instance() or QApplication([])
    monkeypatch.setattr(editor_module,"CATEGORIES_PATH",tmp_path/"categories.json")
    image=tmp_path/"ai-refresh.png"; image.write_bytes(b"not a rendered preview")
    record=ImageRecord(image)
    record.annotation.sdxl_tags=["keep","remove"]
    record.annotation.plain_language=["Keep this sentence.","Remove this sentence."]
    record.modified=True; record.save_sidecar(force=True)
    knowledge=TagDatabase(tmp_path/"tags.json")
    for value in ("keep","remove","manual","automatic"):
        knowledge.add_known_tag(value,category="general")
    characters=CharacterDatabase(tmp_path/"characters"); characters.load()
    editor=editor_module.ImageDataEditor(
        ImageRecord(image),knowledge=knowledge,characters=characters,
        allow_ai=False,image_knowledge_only=True,
    )
    editor.show(); app.processEvents()
    try:
        editor.current_tags.remove("remove")
        editor.current_tags.add("manual")
        editor.prose.setPlainText("Keep this sentence.\nManual sentence.")

        refreshed=ImageRecord(image)
        refreshed.add_tags(["automatic"])
        refreshed.annotation.plain_language.append("Externally confirmed sentence.")
        refreshed.modified=True; refreshed.save_sidecar(force=True)
        editor.refresh_ai_evidence(ImageRecord(image)); app.processEvents()

        assert editor.current_tags.to_list()==["keep","manual","automatic"]
        assert editor.original_tags==["keep","remove","automatic"]
        assert editor._descriptions(editor.prose.toPlainText())==[
            "Keep this sentence.","Manual sentence.","Externally confirmed sentence.",
        ]
        assert editor.original_prose==[
            "Keep this sentence.","Remove this sentence.","Externally confirmed sentence.",
        ]
        assert {chip.value for chip in editor.tag_chips._chips}=={
            "automatic","keep","manual",
        }
        assert editor.has_unsaved_changes()
        assert not editor._edit_snapshot.assess(editor.record).stale

        with patch("qt_app.image_data_editor.QMessageBox.critical") as critical:
            assert editor._save_record()
        critical.assert_not_called()
        saved=ImageRecord(image)
        assert set(saved.annotation.all_structured_tags())=={"keep","manual","automatic"}
        assert saved.annotation.plain_language==[
            "Keep this sentence.","Manual sentence.","Externally confirmed sentence.",
        ]
    finally:
        editor.close(); app.processEvents()


def test_clean_image_editor_ai_refresh_does_not_create_unsaved_changes(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from core import CharacterDatabase,ImageRecord,TagDatabase
    import qt_app.image_data_editor as editor_module

    app=QApplication.instance() or QApplication([])
    monkeypatch.setattr(editor_module,"CATEGORIES_PATH",tmp_path/"categories.json")
    image=tmp_path/"clean-ai-refresh.png"; image.write_bytes(b"not a rendered preview")
    record=ImageRecord(image); record.annotation.sdxl_tags=["existing"]
    record.modified=True; record.save_sidecar(force=True)
    knowledge=TagDatabase(tmp_path/"tags.json")
    knowledge.add_known_tag("existing",category="general")
    knowledge.add_known_tag("automatic",category="general")
    characters=CharacterDatabase(tmp_path/"characters"); characters.load()
    editor=editor_module.ImageDataEditor(
        ImageRecord(image),knowledge=knowledge,characters=characters,
        allow_ai=False,image_knowledge_only=True,
    )
    editor.show(); app.processEvents()
    try:
        refreshed=ImageRecord(image); refreshed.add_tags(["automatic"])
        refreshed.modified=True; refreshed.save_sidecar(force=True)
        editor.refresh_ai_evidence(ImageRecord(image)); app.processEvents()

        assert editor.current_tags.to_list()==["existing","automatic"]
        assert editor.original_tags==["existing","automatic"]
        assert not editor.has_unsaved_changes()
        assert not editor.pending_status.isVisible()
    finally:
        editor.close(); app.processEvents()


def test_existing_knowledge_tag_changes_save_automatically(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from types import SimpleNamespace
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication,QPushButton
    from core import (
        EventBus,TagAliasRelationshipService,TagDatabase,
        TagSemanticRelationshipService,
    )
    import qt_app.knowledge_page as knowledge_module
    from test_knowledge_workbench import ImmediatePool

    # Exercise the real save/result path deterministically; worker scheduling
    # and disabled-during-save behavior have dedicated performance coverage.
    monkeypatch.setattr(knowledge_module.QThreadPool,"globalInstance",
                        staticmethod(lambda:ImmediatePool()))

    app=QApplication.instance() or QApplication([])
    monkeypatch.setattr(knowledge_module,"CATEGORIES_PATH",tmp_path/"categories.json")
    monkeypatch.setattr(knowledge_module,"PATTERNS_PATH",tmp_path/"patterns.json")
    monkeypatch.setattr(knowledge_module,"USER_DATA_DIR",tmp_path/"user")
    tag_path=tmp_path/"tags.json"; knowledge=TagDatabase(tag_path)
    screenshot=knowledge.add_known_tag("screenshot",category="image"); base=knowledge.add_known_tag("image",category="image"); knowledge.save()
    state=SimpleNamespace(knowledge=knowledge,dataset=SimpleNamespace(index=None),events=EventBus())
    page=knowledge_module.KnowledgePage(state); page._ensure_tag_editor(); page.show(); app.processEvents()
    page._confirm_alias_additions=lambda *_args,**_kwargs:True
    try:
        assert not [button for button in page.findChildren(QPushButton) if button.text()=="Caption Ordering…"]
        assert page.order_workspace is page.category_workspace
        assert not hasattr(page,"tag_concept")
        assert page.tag_parent.single and page.tag_parent.add_button.text()=="Choose Base Tag…"
        assert page.tag_implies.add_button.text()=="Add Tag…" and page.tag_conflicts.add_button.text()=="Add Tag…"
        screenshot_index=page.tag_model.index_for_id(screenshot.id); page.tag_list.setCurrentIndex(screenshot_index); page.show_tag(screenshot_index); app.processEvents()
        page._set_workbench_scope("categories"); app.processEvents()
        assert page.order_workspace is not None
        assert page.category_views.currentIndex()==0
        assert page.order_workspace.window() is page.window()
        assert [page.category_views.tabText(index) for index in range(page.category_views.count())]==["Category Structure"]
        assert not [button for button in page.findChildren(QPushButton) if button.text()=="Change Order…" and button.isVisible()]
        opened=[]; monkeypatch.setattr(knowledge_module.QDialog,"exec",lambda dialog:opened.append(dialog.windowTitle()) or knowledge_module.QDialog.Rejected)
        page.show_caption_order(); app.processEvents()
        assert opened==["Arrange Caption Order"] and page.category_views.currentIndex()==0
        assert page.current_tag_id==knowledge.find("screenshot").id
        assert page.categories.find_id_by_label("Composition")
        assert not page.tag_create_button.isVisible()
        assert not [button for button in page.findChildren(QPushButton) if button.text()=="Save SDXL Tag"]

        category_editor=page.tag_category.lineEdit()
        composition_index=page.tag_category.findData(
            page.categories.find_id_by_label("Composition")
        )
        page.tag_category.setCurrentIndex(composition_index)
        page.tag_category.activated.emit(composition_index); app.processEvents()
        page.tag_notes.setPlainText("Automatically persisted note")
        page.tag_priority.setValue(123); page.tag_priority.editingFinished.emit()
        QTest.qWait(page.TAG_AUTOSAVE_DELAY_MS+100); app.processEvents()

        restored=TagDatabase(tag_path).find("screenshot")
        assert restored.category==page.categories.find_id_by_label("Composition")
        assert restored.notes=="Automatically persisted note"
        assert (restored.ordering.priority,restored.ordering.reviewed)==(123,True)
        assert page.tag_save_status.text().startswith("Saved automatically.")
        assert restored.concept_id is None

        semantic_service=TagSemanticRelationshipService(
            knowledge,
            default_path=tmp_path/"defaults"/"relationships.json",
            user_path=tmp_path/"user"/"relationships.json",
        )
        page._tag_semantic_service=semantic_service
        assert page.tag_parent._apply((base.id,)); app.processEvents()
        linked=TagDatabase(tag_path).tags[screenshot.id]
        assert page._tag_semantic_service.effective_for_tag(screenshot.id).parent_id==base.id
        assert TagSemanticRelationshipService(
            TagDatabase(tag_path),
            default_path=tmp_path/"defaults"/"relationships.json",
            user_path=tmp_path/"user"/"relationships.json",
        ).effective_for_tag(screenshot.id).parent_id==base.id
        assert linked.parent_id is None and linked.concept_id is None

        page.tag_name.selectAll()
        QTest.keyClicks(page.tag_name,"screen capture")
        QTest.qWait(page.TAG_AUTOSAVE_DELAY_MS+100); app.processEvents()
        assert TagDatabase(tag_path).tags[screenshot.id].display=="screenshot"
        alias_service=TagAliasRelationshipService(
            knowledge,
            default_path=tmp_path/"defaults"/"relationships.json",
            user_path=tmp_path/"user"/"relationships.json",
        )
        page._tag_alias_service=alias_service
        page.tag_name.editingFinished.emit(); app.processEvents()
        renamed=TagDatabase(tag_path).tags[screenshot.id]
        assert renamed.display=="screen capture"
        assert page._tag_alias_service.effective_for_tag(screenshot.id).aliases==("screenshot",)
        assert TagAliasRelationshipService(
            TagDatabase(tag_path),
            default_path=tmp_path/"defaults"/"relationships.json",
            user_path=tmp_path/"user"/"relationships.json",
        ).effective_for_tag(screenshot.id).aliases==("screenshot",)
        assert renamed.aliases==[]
        assert renamed.provenance[-1]["action"]=="canonical_rename"
        assert page.tag_aliases.values()==("screenshot",)

        page.tag_notes.setPlainText("Flushed when leaving Knowledge")
        page.hide(); app.processEvents()
        assert TagDatabase(tag_path).tags[screenshot.id].notes=="Flushed when leaving Knowledge"
        page.show(); app.processEvents()

        before_invalid_category=tag_path.read_bytes()
        category_editor.selectAll(); QTest.keyClicks(category_editor,"Not a real category")
        # Unsupported category text is rejected when the field completes: the
        # shared bounded selector restores its last valid category rather than
        # attempting an invalid System Knowledge write.
        category_editor.editingFinished.emit(); app.processEvents()
        QTest.qWait(page.TAG_AUTOSAVE_DELAY_MS+100); app.processEvents()
        assert TagDatabase(tag_path).tags[screenshot.id].category==restored.category
        assert category_editor.text()==page.tag_category.itemText(composition_index)
        assert page.tag_category.currentData()==restored.category
        assert tag_path.read_bytes()==before_invalid_category
        assert page.tag_save_status.text().startswith("Saved automatically.")

        page.new_tag(); QTest.keyClicks(page.tag_name,"half-typed new tag")
        QTest.qWait(page.TAG_AUTOSAVE_DELAY_MS+100); app.processEvents()
        assert TagDatabase(tag_path).find("half-typed new tag") is None
        assert not page.tag_create_button.isHidden()
    finally:
        page.close(); app.processEvents()


def test_tag_notes_wait_for_editing_to_finish_before_autosave(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from types import SimpleNamespace
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    from core import EventBus,TagDatabase
    import qt_app.knowledge_page as knowledge_module
    from test_knowledge_workbench import ImmediatePool

    # Exercise the real save/result path deterministically; worker scheduling
    # and disabled-during-save behavior have dedicated performance coverage.
    monkeypatch.setattr(knowledge_module.QThreadPool,"globalInstance",
                        staticmethod(lambda:ImmediatePool()))

    app=QApplication.instance() or QApplication([])
    monkeypatch.setattr(knowledge_module,"CATEGORIES_PATH",tmp_path/"categories.json")
    monkeypatch.setattr(knowledge_module,"PATTERNS_PATH",tmp_path/"patterns.json")
    monkeypatch.setattr(knowledge_module,"USER_DATA_DIR",tmp_path/"user")
    tag_path=tmp_path/"tags.json"; knowledge=TagDatabase(tag_path)
    record=knowledge.add_known_tag("anthropomorphic",category="image"); knowledge.save()
    state=SimpleNamespace(knowledge=knowledge,dataset=SimpleNamespace(index=None),events=EventBus())
    page=knowledge_module.KnowledgePage(state); page._ensure_tag_editor(); page.show(); app.processEvents()
    try:
        index=page.tag_model.index_for_id(record.id)
        page.tag_list.setCurrentIndex(index); page.show_tag(index); app.processEvents()
        page.tag_notes.setFocus(); QTest.keyClicks(page.tag_notes,"A human-like character")

        QTest.qWait(page.TAG_AUTOSAVE_DELAY_MS+100); app.processEvents()
        assert TagDatabase(tag_path).tags[record.id].notes==""
        assert page._tag_save_pending and not page._tag_save_timer.isActive()
        assert page.tag_save_status.text()=="Notes changed. Saving when editing finishes."

        QTest.keyClicks(page.tag_notes," with animal features")
        QTest.qWait(page.TAG_AUTOSAVE_DELAY_MS+100); app.processEvents()
        assert TagDatabase(tag_path).tags[record.id].notes==""

        page.tag_content_flags.setFocus(); app.processEvents()
        assert TagDatabase(tag_path).tags[record.id].notes==(
            "A human-like character with animal features"
        )
        assert not page._tag_save_pending
        assert page.tag_save_status.text().startswith("Saved automatically.")
    finally:
        page.close(); app.processEvents()


def test_tag_paste_retains_quoted_commas_and_deduplicates():
    from qt_app.tag_editor import parse_tag_paste

    assert parse_tag_paste('solo, "city, night", 雪, SOLO')==["solo","city, night","雪"]


def test_tag_palette_searches_aliases_and_bounds_large_results(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    from core import CategoryRegistry,TagDatabase
    from core.paths import DEFAULTS_DIR
    from qt_app.tag_editor import (
        TagChoiceChip,TagPalette,decode_tag_drag_values,
    )

    app=QApplication.instance() or QApplication([])
    knowledge=TagDatabase(tmp_path/"tags.json")
    for index in range(205): knowledge.add_known_tag(f"palette tag {index:03d}",category="appearance_body")
    target=knowledge.find("palette tag 204"); target.aliases=["hidden alias"]
    species_target=knowledge.add_known_tag("skin target",category="appearance_skin"); species_target.aliases=["scoped alias"]
    outside=knowledge.add_known_tag("outside category tag",category="character_identity"); outside.aliases=["scoped alias"]; knowledge._rebuild_lookup()
    categories=CategoryRegistry(DEFAULTS_DIR/"categories.json",tmp_path/"categories.json")
    species=categories.get("appearance_skin"); categories.update(species.id,name=species.name,parent_id=species.parent_id,description=species.description,color="#345678")
    palette=TagPalette(knowledge,categories); palette.resize(1000,520); palette.show(); app.processEvents()
    try:
        assert palette.filters_panel.isHidden()
        QTest.mouseClick(palette.filter_toggle,Qt.LeftButton); app.processEvents()
        assert palette.filters_panel.isVisible()
        assert len({
            palette.availability.geometry().top(),
            palette.main.geometry().top(),
            palette.child.geometry().top(),
        })==1
        assert palette.filters_panel.geometry().bottom()<=palette.count.geometry().top()
        QTest.mouseClick(palette.filter_toggle,Qt.LeftButton); app.processEvents()
        assert [palette.main.itemData(index) for index in range(3)]==["__favorites__","__recent__","__all__"]
        assert palette.main.itemText(2)=="All (207)"
        appearance=palette.main.findData("appearance"); assert appearance>=0
        palette.main.setCurrentIndex(appearance); app.processEvents()
        assert palette.child.isEnabled()
        assert palette.child.itemText(0)=="All child categories"
        chips=palette.container.findChildren(TagChoiceChip)
        assert len(chips)==palette.PAGE_SIZE
        requested=[]; palette.tag_requested.connect(requested.append)
        QTest.mouseClick(chips[0],Qt.LeftButton,pos=chips[0].label.geometry().center())
        assert requested==[]
        assert QApplication.focusWidget() is chips[0]
        QTest.mouseClick(
            chips[1],Qt.LeftButton,Qt.ControlModifier,
            pos=chips[1].label.geometry().center(),
        )
        assert palette.selected_values()==(chips[0].value,chips[1].value)
        assert decode_tag_drag_values(chips[0]._drag_mime_data())==(
            chips[0].value,chips[1].value,
        )
        action_menu=palette.choice_actions_menu(chips[0],chips[0].value)
        assert [
            action.text() for action in action_menu.actions()
            if not action.isSeparator()
        ]==["Add to This Image","Add to Favorites"]
        action_menu.actions()[0].trigger()
        assert requested==[chips[0].value]
        assert "Drag to confirmed tags" in chips[0].accessibleName()
        assert palette.more.isVisible()
        assert palette.more.geometry().bottom()<=palette.scroll.geometry().top()
        assert not palette.more.geometry().intersects(palette.count.geometry())
        palette.set_state(present=["palette tag 000"]); app.processEvents()
        assert not any(
            item.property("tagValue")=="palette tag 000"
            for item in palette._buttons
        )
        palette.focus_after_added("palette tag 000"); app.processEvents()
        assert QApplication.focusWidget().property("tagValue")=="palette tag 001"
        menus=[]; palette._favorite_menu=lambda *_args:menus.append(True)
        QTest.keyClick(QApplication.focusWidget(),Qt.Key_F10,Qt.ShiftModifier)
        assert menus==[True]
        palette.search.setText("palette tag 000"); QTest.qWait(200); app.processEvents()
        assert "1 already on this image" in palette._empty_label.text()
        assert "exact searched tag status" in palette._empty_label.text()
        assert "Already on This Image" in palette.query_outcome.text()
        assert palette.query_outcome_action.text()=="Show Confirmed Tag"
        shown=[]; palette.show_present_requested.connect(shown.append)
        palette.query_outcome_action.click()
        assert shown==["palette tag 000"]
        palette.availability.setCurrentIndex(
            palette.availability.findData("present")
        )
        app.processEvents()
        present=next(item for item in palette._buttons if item.property("tagValue")=="palette tag 000")
        assert not present.isEnabled() and "Already on this image" in present.accessibleName()
        palette.availability.setCurrentIndex(
            palette.availability.findData("eligible")
        )
        palette.search.clear()
        app.processEvents()
        palette.search.setText("brand new reusable tag"); QTest.qWait(200); app.processEvents()
        assert "No reusable exact match" in palette.query_outcome.text()
        assert palette.query_outcome_action.text()=="Create New Tag…"
        created=[]; palette.create_requested.connect(created.append)
        palette.query_outcome_action.click()
        assert created==["brand new reusable tag"]
        palette.search.setText("hidden alias"); QTest.qWait(200); app.processEvents()
        assert "Eligible to Add" in palette.query_outcome.text()
        assert palette.query_outcome_action.text()=="Add to This Image"
        buttons=[item for item in palette.container.findChildren(TagChoiceChip) if item.property("tagValue")=="palette tag 204"]
        assert len(buttons)==1
        assert "Appearance → Body" in buttons[0].text()
        assert "Other Names: hidden alias" in buttons[0].toolTip()
        species_index=palette.child.findData("appearance_skin"); assert species_index>=0; palette.child.setCurrentIndex(species_index)
        palette.search.setText("scoped alias"); QTest.qWait(200); app.processEvents()
        assert "Ambiguous exact alias" in palette.query_outcome.text()
        assert not palette.query_outcome_action.isVisible()
        scoped=palette.container.findChildren(TagChoiceChip)
        assert [chip.value for chip in scoped]==["skin target"]
        assert scoped[0].objectName()=="sdxlTagChip" and "#345678" in scoped[0].styleSheet()
        assert "Other Names: scoped alias" in scoped[0].toolTip()
        palette.main.setCurrentIndex(2); app.processEvents()
        assert {chip.value for chip in palette.container.findChildren(TagChoiceChip)}=={"skin target","outside category tag"}
    finally:
        palette.close(); app.processEvents()


def test_image_editor_add_tags_keeps_search_results_and_actions_separate(
    monkeypatch,tmp_path,
):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtCore import QPoint
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    from core import CharacterDatabase,ImageRecord,TagDatabase
    import qt_app.image_data_editor as editor_module

    app=QApplication.instance() or QApplication([])
    monkeypatch.setattr(editor_module,"CATEGORIES_PATH",tmp_path/"categories.json")
    image=tmp_path/"sample.png"; image.write_bytes(b"synthetic image")
    record=ImageRecord(image)
    knowledge=TagDatabase(tmp_path/"tags.json")
    for index in range(20):
        knowledge.add_known_tag(
            f"wrist accessory {index:02d}",category="clothing_accessories"
        )
    characters=CharacterDatabase(tmp_path/"characters"); characters.load()
    editor=editor_module.ImageDataEditor(
        record,knowledge=knowledge,characters=characters,allow_ai=False,
    )
    editor.resize(1180,760); editor.show(); app.processEvents()

    def mapped_rect(widget):
        return widget.rect().translated(
            widget.mapTo(editor,QPoint(0,0))
        )

    try:
        editor.tag_activity_tabs.setCurrentWidget(editor.available_tags_group)
        editor.tag_palette.search.setText("wrist")
        QTest.qWait(200); app.processEvents()

        search=mapped_rect(editor.tag_palette.search)
        outcome=mapped_rect(editor.tag_palette.query_outcome)
        outcome_action=mapped_rect(editor.tag_palette.query_outcome_action)
        filters=mapped_rect(editor.tag_palette.filter_toggle)
        count=mapped_rect(editor.tag_palette.count)
        results=mapped_rect(editor.tag_palette.scroll)
        add_selected=mapped_rect(editor.add_palette_selected_button)

        assert editor.size().height()==760
        assert editor.tag_activity_tabs.height()>=260
        viewport=editor.available_tags_group.viewport()
        assert viewport.rect().contains(editor.add_palette_selected_button.rect().translated(
            editor.add_palette_selected_button.mapTo(viewport,QPoint(0,0))))
        assert editor.tag_palette.scroll.height()>=140
        assert search.bottom()<min(outcome.top(),outcome_action.top())
        assert filters.bottom()<min(outcome.top(),outcome_action.top())
        assert filters.bottom()<count.top()
        assert count.bottom()<results.top()
        assert results.bottom()<add_selected.top()
        assert "No reusable exact match" in editor.tag_palette.query_outcome.text()
        assert editor.tag_palette.count.text()=="Showing 20 of 20"
    finally:
        editor._confirm_discard=lambda:True
        editor.close(); app.processEvents()


def test_tag_chips_use_category_accent_and_keyboard_removal(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QContextMenuEvent
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    from core import CategoryRegistry,TagDatabase
    from core.paths import DEFAULTS_DIR
    from qt_app.tag_editor import TagChip,TagChipEditor

    app=QApplication.instance() or QApplication([])
    categories=CategoryRegistry(DEFAULTS_DIR/"categories.json",tmp_path/"categories.json")
    body=categories.get("appearance_body")
    categories.update(body.id,name=body.name,parent_id=body.parent_id,description=body.description,color="#345678")
    knowledge=TagDatabase(tmp_path/"tags.json")
    for index in range(120): knowledge.add_known_tag(f"visible chip {index:03d}",category="appearance_body")
    editor=TagChipEditor(); editor.set_tags([record.display for record in knowledge.tags.values()],knowledge,categories); editor.show(); app.processEvents()
    removed=[]
    editor.remove_requested.connect(removed.append)
    try:
        chips=editor._chips
        assert len(chips)==120
        assert chips[0].label.testAttribute(Qt.WA_TransparentForMouseEvents)
        edited=[]; ignored=[]
        editor.edit_requested.connect(edited.append); editor.remove_ignore_requested.connect(ignored.append)
        menu=chips[0].image_actions_menu(); actions={action.text():action for action in menu.actions() if not action.isSeparator()}
        actions["Open Tag Details\u2026"].trigger()
        assert edited==[knowledge.find(chips[0].value).id]
        assert list(actions)[:3]==[
            "Open Tag Details\u2026",
            "Remove from This Image",
            "Remove from This Image and Add to Its Ignore List",
        ]
        actions["Remove from This Image and Add to Its Ignore List"].trigger()
        assert ignored==[chips[0].value]
        assert "#345678" in chips[0].styleSheet()
        assert "Category Appearance → Body" in chips[0].accessibleName()
        menus=[]; chips[0]._menu=lambda _position:menus.append(True)
        position=chips[0].label.geometry().center()
        QApplication.sendEvent(chips[0],QContextMenuEvent(QContextMenuEvent.Mouse,position,chips[0].mapToGlobal(position)))
        assert menus==[True]
        chips[0].setFocus(); QTest.keyClick(chips[0],Qt.Key_F10,Qt.ShiftModifier)
        assert menus==[True,True]
        chips[0].setFocus(); QTest.keyClick(chips[0],Qt.Key_Delete)
        assert removed==[chips[0].value]

        readonly=TagChipEditor(editable=False,show_status=False)
        unicode_value="雪景色 with an intentionally very long untruncated SDXL Tag name"
        knowledge.add_known_tag(unicode_value,category="appearance_body")
        readonly.set_tags([unicode_value],knowledge,categories); readonly.show(); app.processEvents()
        readonly_chip=readonly._chips[0]
        chosen=[]; readonly.chosen.connect(chosen.append)
        readonly_chip.setFocus(); QTest.keyClick(readonly_chip,Qt.Key_Return)
        assert chosen==[unicode_value]
        readonly_chip.setFocus(); QTest.keyClick(readonly_chip,Qt.Key_Delete)
        assert not readonly_chip.remove_button.isVisible()
        assert readonly_chip.accessibleName().startswith(f"Confirmed SDXL Tag {unicode_value}")
        assert removed==[chips[0].value]
        readonly.close()

        selectable=TagChipEditor(editable=False,show_status=False,selectable=True)
        selectable.set_tags(
            [unicode_value,"visible chip 001"],
            knowledge,
            categories,
            enabled={unicode_value:True,"visible chip 001":False},
            tooltips={unicode_value:"Explain this reviewed relationship"},
        )
        selectable.show(); app.processEvents()
        selectable._chips[0].setFocus(); QTest.keyClick(selectable._chips[0],Qt.Key_Space)
        assert selectable.selected_values()==(unicode_value,)
        assert not selectable._chips[0].selection_mark.pixmap().isNull()
        assert "Selected." in selectable._chips[0].accessibleName()
        description=selectable._chips[0].accessibleDescription()
        assert "Meaning & Usage: Not yet reviewed." in description
        assert "Category: Appearance → Body" in description
        assert description.endswith("Explain this reviewed relationship")
        QTest.keyClick(
            selectable._chips[0],Qt.Key_Space,Qt.ControlModifier,
        )
        assert selectable.selected_values()==()
        assert selectable._chips[0].hasFocus()
        assert selectable._chips[0].selection_mark.pixmap().isNull()
        assert "Selected." not in selectable._chips[0].accessibleName()
        selectable.select_values((unicode_value,"visible chip 001"))
        assert selectable.selected_values()==(unicode_value,)
        selectable.set_tags(
            [unicode_value,"visible chip 001"],
            knowledge,
            categories,
            state_indicators={
                unicode_value:(
                    "Conflict needing review","#f28c28","dashed",
                ),
            },
        )
        assert selectable._chips[0].state_mark.text()=="⚠"
        assert "Conflict needing review" in selectable._chips[0].accessibleName()
        selectable.close()
    finally:
        editor.close(); app.processEvents()


def test_chip_layout_refresh_reuses_widgets_without_temporary_windows(
    monkeypatch,tmp_path,
):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtCore import QCoreApplication,QEvent,Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication,QLabel,QVBoxLayout,QWidget
    from shiboken6 import getCppPointer
    from core import CategoryRegistry,TagDatabase
    from core.paths import DEFAULTS_DIR
    from qt_app.tag_editor import FlowLayout,TagChipEditor,TagPalette

    app=QApplication.instance() or QApplication([])
    owner=QWidget(); flow=FlowLayout(owner)
    children=[QLabel(f"chip {index}",owner) for index in range(4)]
    for child in children:flow.addWidget(child)
    owner.show(); app.processEvents()
    top_levels={getCppPointer(widget)[0] for widget in app.topLevelWidgets()}
    flow.clear()
    assert all(child.parent() is owner for child in children)
    assert {
        getCppPointer(widget)[0] for widget in app.topLevelWidgets()
    }==top_levels
    QCoreApplication.sendPostedEvents(None,QEvent.DeferredDelete)
    assert not owner.findChildren(QLabel)
    owner.close()

    categories=CategoryRegistry(
        DEFAULTS_DIR/"categories.json",tmp_path/"categories.json",
    )
    knowledge=TagDatabase(tmp_path/"tags.json")
    for index in range(100):
        knowledge.add_known_tag(
            f"reusable chip {index:03d}",category="appearance_body",
        )
    editor=TagChipEditor(selectable=True)
    values=[f"reusable chip {index:03d}" for index in range(56)]
    editor.set_tags(values,knowledge,categories)
    palette=TagPalette(knowledge,categories)
    host=QWidget(); host_layout=QVBoxLayout(host)
    host_layout.addWidget(editor); host_layout.addWidget(palette)
    host.show(); host.activateWindow(); app.processEvents()
    try:
        editor.select_values(("reusable chip 010",))
        editor.focus_tag("reusable chip 010")
        retained_editor_chip=editor._chips[10]
        app.processEvents()
        assert QApplication.focusWidget() is retained_editor_chip
        top_levels={getCppPointer(widget)[0] for widget in app.topLevelWidgets()}

        editor.set_tags(
            [*values[:20],"new reusable chip",*values[20:]],
            knowledge,categories,
        )
        QTest.qWait(1); app.processEvents()

        assert editor._chips[10] is retained_editor_chip
        assert editor.selected_values()==("reusable chip 010",)
        assert {
            getCppPointer(widget)[0] for widget in app.topLevelWidgets()
        }==top_levels
        assert all(
            chip.parent() is editor.container for chip in editor._chips
        )

        retained_palette_chip=palette._buttons[10]
        top_levels={getCppPointer(widget)[0] for widget in app.topLevelWidgets()}
        palette.set_state(present=("reusable chip 000",))
        QTest.qWait(1); app.processEvents()
        assert retained_palette_chip in palette._buttons
        assert {
            getCppPointer(widget)[0] for widget in app.topLevelWidgets()
        }==top_levels
        assert all(
            chip.parent() is palette.container for chip in palette._buttons
        )
    finally:
        host.close(); app.processEvents()


def test_large_tag_palette_refresh_is_bounded_and_reuses_visible_chips(
    monkeypatch,tmp_path,
):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from core import CategoryRegistry,TagDatabase,TagRecord
    from core.paths import DEFAULTS_DIR
    from qt_app.tag_editor import TagPalette

    app=QApplication.instance() or QApplication([])
    categories=CategoryRegistry(
        DEFAULTS_DIR/"categories.json",tmp_path/"categories.json",
    )
    knowledge=TagDatabase(tmp_path/"tags.json")
    knowledge.tags={
        f"large_tag_{index:05d}":TagRecord(
            id=f"large_tag_{index:05d}",
            display=f"large tag {index:05d}",
            category="appearance_body",
        )
        for index in range(11_050)
    }
    knowledge._rebuild_lookup()
    palette=TagPalette(knowledge,categories)
    palette.show(); app.processEvents()
    retained=palette._buttons[10]
    try:
        started=perf_counter()
        palette.set_state(
            present=("large tag 00000",),
            conflicts={"large tag 00001":("Synthetic conflict",)},
        )
        elapsed=perf_counter()-started
        app.processEvents()

        assert elapsed<0.2
        assert retained in palette._buttons
        assert len(palette._buttons)==80
        assert palette.count.text()=="Showing 80 of 11,048"
    finally:
        palette.close(); app.processEvents()


def test_image_editor_chip_removal_is_staged_ignored_and_undoable(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from core import CharacterDatabase,ImageRecord,TagDatabase
    import qt_app.image_data_editor as editor_module

    app=QApplication.instance() or QApplication([])
    monkeypatch.setattr(editor_module,"CATEGORIES_PATH",tmp_path/"categories.json")
    image=tmp_path/"sample.png"; image.write_bytes(b"not a rendered preview")
    record=ImageRecord(image); record.annotation.global_tags["subject"]=["blue eyes","solo"]
    knowledge=TagDatabase(tmp_path/"tags.json"); knowledge.add_known_tag("blue eyes",category="appearance_body"); knowledge.add_known_tag("solo",category="subject_count")
    characters=CharacterDatabase(tmp_path/"characters"); characters.load()
    editor=editor_module.ImageDataEditor(record,knowledge=knowledge,characters=characters,allow_ai=False)
    editor.show(); app.processEvents()
    try:
        target=editor.tag_chips._chips[editor.tag_chips.index_of("blue eyes")]; target.setFocus()
        requested=[]; editor.edit_tag_requested.connect(lambda stable_id,source:requested.append((stable_id,source)))
        target.edit_requested.emit(target.stable_id)
        assert requested==[(knowledge.find("blue eyes").id,editor)]
        editor._remove_and_ignore_chip_tag("blue eyes")
        assert "blue eyes" not in editor.current_tags
        assert editor.pending_ignored_tags=={"blue eyes":"blue eyes"}
        assert record.annotation.global_tags["subject"]==["blue eyes","solo"]
        assert editor.pending_status.isVisible()
        assert QApplication.focusWidget() in editor.tag_chips._chips
        editor._undo_tag_change()
        assert editor.current_tags.to_list()==["blue eyes","solo"]
        assert editor.pending_ignored_tags=={}
        assert record.annotation.global_tags["subject"]==["blue eyes","solo"]
        assert not editor.pending_status.isVisible()
    finally:
        editor.close(); app.processEvents()


def test_image_editor_tag_ingress_requires_explicit_ignore_restore_and_rule_review(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from unittest.mock import patch
    from PySide6.QtWidgets import QApplication
    from core import AIEvidence,CharacterDatabase,ImageRecord,TagDatabase
    import qt_app.image_data_editor as editor_module

    class GuardedEngine:
        def __init__(self):
            self.blocked={"watermark"}
            self.warnings=[]
        def is_evidence_rejected(self,value):
            return value.casefold() in self.blocked
        def conflict_warnings(self,_image,_before,_after):
            return list(self.warnings)
        def is_redundant_addition(self,*_args,**_kwargs):
            raise AssertionError("Training-projection minimization must not prune confirmed facts.")

    app=QApplication.instance() or QApplication([])
    monkeypatch.setattr(editor_module,"CATEGORIES_PATH",tmp_path/"categories.json")
    image=tmp_path/"sample.png"; image.write_bytes(b"not a rendered preview")
    record=ImageRecord(image)
    record.annotation.global_tags["subject"]=["solo"]
    record.annotation.source["rejected_tags"]=["blue eyes"]
    record.annotation.ai_evidence=[
        AIEvidence(
            model_id="tagger",
            kind="sdxl_tags",
            tags=[{"tag":"blue eyes","confidence":0.9}],
            decisions={"blue eyes":"rejected"},
        ),
    ]
    knowledge=TagDatabase(tmp_path/"tags.json")
    for value,category in (
        ("solo","subject_count"),
        ("blue eyes","appearance_body"),
        ("watermark","metadata"),
        ("questionable","rating"),
    ):
        knowledge.add_known_tag(value,category=category)
    characters=CharacterDatabase(tmp_path/"characters"); characters.load()
    editor=editor_module.ImageDataEditor(
        record,knowledge=knowledge,characters=characters,allow_ai=False,
    )
    engine=GuardedEngine()
    editor.automation_engine=engine
    monkeypatch.setattr(editor_module,"active_automation_engine",lambda _knowledge=None:engine)
    editor.show(); app.processEvents()
    try:
        monkeypatch.setattr(editor,"_confirm_restore_ignored_tags",lambda _values:False)
        assert not editor._stage_add_tag("blue eyes")
        assert "blue eyes" not in editor.current_tags
        assert editor.pending_restored_tags==set()

        monkeypatch.setattr(editor,"_confirm_restore_ignored_tags",lambda values:tuple(values)==("blue eyes",))
        assert editor._stage_add_tag("blue eyes")
        assert "blue eyes" in editor.current_tags
        assert editor.pending_restored_tags=={"blue eyes"}
        assert record.annotation.source["rejected_tags"]==["blue eyes"]
        assert record.annotation.ai_evidence[0].decisions["blue eyes"]=="rejected"

        editor._undo_tag_change()
        assert "blue eyes" not in editor.current_tags
        assert editor.pending_restored_tags==set()
        assert record.annotation.source["rejected_tags"]==["blue eyes"]

        assert editor.current_tags.add("blue eyes")
        assert not editor._save_record()
        assert record.annotation.global_tags["subject"]==["solo"]
        assert record.annotation.source["rejected_tags"]==["blue eyes"]
        assert editor.current_tags.remove("blue eyes")

        with patch("qt_app.image_data_editor.QMessageBox.information") as information:
            assert not editor._stage_add_tag("watermark")
        assert "watermark" not in editor.current_tags
        assert "Automation" in information.call_args.args[2]

        editor.automation_engine.warnings=["Rating conflict: safe and questionable."]
        monkeypatch.setattr(editor,"_confirm_diagnostic_tag_conflicts",lambda _warnings:False)
        assert not editor._stage_add_tags_batch(("questionable","blue eyes"))
        assert "questionable" not in editor.current_tags
        assert "blue eyes" not in editor.current_tags

        monkeypatch.setattr(editor,"_confirm_diagnostic_tag_conflicts",lambda warnings:bool(warnings))
        assert editor._stage_add_tags_batch(("questionable","blue eyes"))==("questionable","blue eyes")
        assert editor.pending_restored_tags=={"blue eyes"}
        editor._undo_tag_change()
        assert editor.current_tags.to_list()==["solo"]
        assert editor.pending_restored_tags==set()
    finally:
        editor.close(); app.processEvents()


def test_image_editor_discard_findings_stages_ignores_until_save(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QAbstractItemView,QApplication
    from core import AIEvidence,CharacterDatabase,ImageRecord,TagDatabase
    import qt_app.image_data_editor as editor_module

    app=QApplication.instance() or QApplication([])
    monkeypatch.setattr(editor_module,"CATEGORIES_PATH",tmp_path/"categories.json")
    image=tmp_path/"sample.png"; image.write_bytes(b"not a rendered preview")
    record=ImageRecord(image)
    record.annotation.ai_evidence=[
        AIEvidence(
            model_id="tagger",
            kind="sdxl_tags",
            tags=[{"tag":"blue eyes","confidence":0.9}],
            decisions={},
        ),
        AIEvidence(
            model_id="captioner",
            kind="plain_language",
            plain_language="A person smiles.",
            decisions={},
        ),
    ]
    knowledge=TagDatabase(tmp_path/"tags.json")
    knowledge.add_known_tag("blue eyes",category="appearance_body")
    characters=CharacterDatabase(tmp_path/"characters"); characters.load()
    editor=editor_module.ImageDataEditor(
        record,
        knowledge=knowledge,
        characters=characters,
        allow_ai=False,
        image_knowledge_only=True,
    )
    editor.show(); app.processEvents()
    try:
        assert editor.pending_tag_chips.selectable
        assert editor.pending_tag_chips.draggable
        assert editor.description_suggestions.selectionMode()==QAbstractItemView.ExtendedSelection
        assert editor.description_suggestions.selectionBehavior()==QAbstractItemView.SelectRows
        assert editor.ignored_items.selectionMode()==QAbstractItemView.ExtendedSelection
        assert editor.ignored_items.selectionBehavior()==QAbstractItemView.SelectRows
        assert editor.confirm_suggestions.text()=="Add Selected"
        assert editor.discard_suggestions.text()=="Ignore Selected on This Image"
        assert editor.restore_ignored_button.text()=="Restore Selected"
        assert len(editor.pending_tag_chips._chips)==1
        assert editor.description_suggestions.topLevelItemCount()==1

        editor.pending_tag_chips._chips[0].selection_requested.emit(
            "blue eyes",Qt.NoModifier
        )
        editor.description_suggestions.topLevelItem(0).setSelected(True)
        app.processEvents()
        assert "2 selected" in editor.suggestion_status.text()
        assert not editor.has_unsaved_changes()

        editor._refresh_suggestions(); app.processEvents()
        assert editor._selected_pending_tag_values()==("blue eyes",)
        assert len(editor.description_suggestions.selectedItems())==1
        assert "2 selected" in editor.suggestion_status.text()

        editor._ignore_selected_suggestions(); app.processEvents()
        assert editor.pending_ignored_tags=={"blue eyes":"blue eyes"}
        assert editor.pending_ignored_descriptions=={"a person smiles":"A person smiles."}
        assert record.annotation.source.get("rejected_tags",[])==[]
        assert record.annotation.source.get("rejected_descriptions",[])==[]
        assert all(not evidence.decisions for evidence in record.annotation.ai_evidence)
        assert not record.sidecar_path.exists()
        assert editor.ignored_items.topLevelItemCount()==2
        assert editor.has_unsaved_changes()
        assert editor.pending_status.isVisible()

        for index in range(editor.ignored_items.topLevelItemCount()):
            editor.ignored_items.topLevelItem(index).setSelected(True)
        app.processEvents()
        assert "2 selected" in editor.ignored_status.text()

        editor._refresh_ignored_items(); app.processEvents()
        assert len(editor.ignored_items.selectedItems())==2
        assert "2 selected" in editor.ignored_status.text()

        editor._restore_selected_ignores(); app.processEvents()
        assert editor.pending_ignored_tags=={}
        assert editor.pending_ignored_descriptions=={}
        assert record.annotation.source.get("rejected_tags",[])==[]
        assert record.annotation.source.get("rejected_descriptions",[])==[]
        assert all(not evidence.decisions for evidence in record.annotation.ai_evidence)
        assert not record.sidecar_path.exists()
        assert not editor.has_unsaved_changes()

        editor.pending_tag_chips._chips[0].selection_requested.emit(
            "blue eyes",Qt.NoModifier
        )
        editor.description_suggestions.topLevelItem(0).setSelected(True)
        editor._ignore_selected_suggestions(); app.processEvents()
        assert editor._save_record()
        assert record.annotation.source["rejected_tags"]==["blue eyes"]
        assert record.annotation.source["rejected_descriptions"]==["A person smiles."]
        assert record.annotation.ai_evidence[0].decisions["blue eyes"]=="rejected"
        assert record.annotation.ai_evidence[1].decisions["plain_language"]=="rejected"
        assert record.sidecar_path.exists()
        assert not editor.has_unsaved_changes()

        sidecar_before_restore=record.sidecar_path.read_bytes()
        for index in range(editor.ignored_items.topLevelItemCount()):
            editor.ignored_items.topLevelItem(index).setSelected(True)
        editor._restore_selected_ignores(); app.processEvents()
        assert editor.pending_restored_tags=={"blue eyes"}
        assert editor.pending_restored_descriptions=={"a person smiles"}
        assert record.annotation.source["rejected_tags"]==["blue eyes"]
        assert record.annotation.source["rejected_descriptions"]==["A person smiles."]
        assert record.sidecar_path.read_bytes()==sidecar_before_restore
        assert editor.has_unsaved_changes()

        assert editor._save_record()
        assert record.annotation.source.get("rejected_tags",[])==[]
        assert record.annotation.source.get("rejected_descriptions",[])==[]
        assert "blue eyes" not in record.annotation.ai_evidence[0].decisions
        assert "plain_language" not in record.annotation.ai_evidence[1].decisions
        assert not editor.has_unsaved_changes()
    finally:
        editor.close(); app.processEvents()


def test_image_editor_add_selected_keeps_typed_workspace_and_focuses_successor(
    monkeypatch,tmp_path,
):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from unittest.mock import patch
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication
    from core import CharacterDatabase,ImageRecord,TagDatabase
    import qt_app.image_data_editor as editor_module

    app=QApplication.instance() or QApplication([])
    monkeypatch.setattr(
        editor_module,"CATEGORIES_PATH",tmp_path/"categories.json",
    )
    image=tmp_path/"review-continuity.png"
    image.write_bytes(b"not a rendered preview")
    tags=["blue eyes","green hair","soft smile"]
    descriptions=[
        "The subject faces the viewer.",
        "Green hair frames the subject's face.",
        "The subject has a soft smile.",
    ]
    record=ImageRecord(image)
    record.annotation.source["candidate_findings"]=[
        *(
            {"kind":"tag","value":value,"sources":["TXT caption"]}
            for value in tags
        ),
        *(
            {"kind":"description","value":value,"sources":["TXT caption"]}
            for value in descriptions
        ),
    ]
    knowledge=TagDatabase(tmp_path/"tags.json")
    for value in tags:
        knowledge.add_known_tag(value,category="general")
    characters=CharacterDatabase(tmp_path/"characters"); characters.load()
    editor=editor_module.ImageDataEditor(
        record,knowledge=knowledge,characters=characters,
        allow_ai=False,image_knowledge_only=True,
    )
    editor.show(); editor.activateWindow(); app.processEvents()
    try:
        editor.tabs.setCurrentWidget(editor.image_data_tab)
        middle_chip=editor.pending_tag_chips._chips[1]
        middle_chip.selection_requested.emit(middle_chip.value,Qt.NoModifier)
        middle_chip.setFocus(); app.processEvents()

        with patch.object(
            editor.pending_tag_chips,"focus_index",
            wraps=editor.pending_tag_chips.focus_index,
        ) as focus_tag:
            editor._confirm_selected_tag_suggestions(); app.processEvents()

        assert editor.tabs.currentWidget() is editor.image_data_tab
        assert editor.current_tags.to_list()==["green hair"]
        assert [chip.value for chip in editor.pending_tag_chips._chips]==[
            "blue eyes","soft smile",
        ]
        focus_tag.assert_called_with(1)
        assert not record.sidecar_path.exists()

        editor.pending_tag_chips.select_values(("blue eyes","soft smile"))
        editor._confirm_selected_tag_suggestions(); app.processEvents()
        assert editor.tabs.currentWidget() is editor.image_data_tab
        assert not editor.pending_tag_chips._chips
        assert editor.pending_tag_empty.isVisible()

        editor.tabs.setCurrentWidget(editor.description_tab)
        middle_description=editor.description_suggestions.topLevelItem(1)
        editor.description_suggestions.setCurrentItem(middle_description)
        middle_description.setSelected(True)
        editor.description_suggestions.setFocus(); app.processEvents()

        with patch.object(
            editor.description_suggestions,"setFocus",
            wraps=editor.description_suggestions.setFocus,
        ) as focus_description:
            editor._confirm_selected_description_suggestions(); app.processEvents()

        assert editor.tabs.currentWidget() is editor.description_tab
        assert editor._descriptions(editor.prose.toPlainText())==[
            descriptions[1],
        ]
        assert editor.description_suggestions.topLevelItemCount()==2
        assert editor.description_suggestions.currentItem().text(0)==descriptions[2]
        assert editor.description_suggestions.currentItem().isSelected()
        focus_description.assert_called_once_with()

        for index in range(editor.description_suggestions.topLevelItemCount()):
            editor.description_suggestions.topLevelItem(index).setSelected(True)
        editor._choose_description_use=lambda current,selected:(
            "combined",[*current,*selected],
        )
        editor._confirm_selected_description_suggestions(); app.processEvents()
        assert editor.tabs.currentWidget() is editor.description_tab
        assert editor.description_suggestions.topLevelItemCount()==0
        assert editor.description_suggestion_empty.isVisible()
        assert not record.sidecar_path.exists()
        assert editor.has_unsaved_changes()
    finally:
        editor._confirm_discard=lambda:True
        editor.close(); app.processEvents()


@pytest.mark.parametrize("theme",("light","dark"))
def test_description_actions_follow_pending_selection_and_sources(monkeypatch,tmp_path,theme):
    import os
    from pathlib import Path
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QFont,QFontDatabase,QImage
    from PySide6.QtWidgets import QApplication,QDialog
    from core import AIEvidence,AppSettings,CharacterDatabase,ImageRecord,TagDatabase
    from core.source_inspection import EvidenceSource,ImageEvidenceReport
    from qt_app.theme import apply_theme
    import qt_app.image_data_editor as module

    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    monkeypatch.setattr(module,"CATEGORIES_PATH",tmp_path/"categories.json")
    monkeypatch.setattr(module.MetadataSyncService,"is_available",lambda _self:False)
    app=QApplication.instance() or QApplication([])
    old_style=app.styleSheet(); old_palette=app.palette(); old_font=app.font()
    if os.name=="nt":
        for filename in ("segoeui.ttf","segoeuib.ttf"):
            assert QFontDatabase.addApplicationFont(str(
                Path(os.environ.get("WINDIR","C:/Windows"))/"Fonts"/filename
            ))>=0
        app.setFont(QFont("Segoe UI",10))
    image=tmp_path/"synthetic.png"
    preview=QImage(240,320,QImage.Format_RGB32); preview.fill(Qt.gray)
    assert preview.save(str(image))
    record=ImageRecord(image)
    confirmed="A collection of colorful objects rests on a table."
    record.annotation.plain_language=[confirmed]
    ai="A green pyramid stands in the background."
    txt="A red cube rests near the edge."
    metadata="A blue sphere sits in the center."
    record.annotation.ai_evidence=[AIEvidence(
        model_id="synthetic",kind="plain_language",plain_language=ai,
    )]
    report=ImageEvidenceReport(image,[
        EvidenceSource("TXT caption",available=True,plain_language=[txt],raw_text=txt),
        EvidenceSource("Image metadata",available=True,plain_language=[metadata],
                       description_fields={"Description":metadata}),
    ])
    characters=CharacterDatabase(tmp_path/"characters"); characters.load()
    editor=module.ImageDataEditor(
        record,report,AppSettings(),knowledge=TagDatabase(tmp_path/"tags.json"),
        characters=characters,allow_ai=False,image_knowledge_only=True,
        source_correction_available=True,preview_image=preview,
    )
    try:
        apply_theme(app,theme)
        editor.tabs.setCurrentWidget(editor.description_tab)
        editor.resize(1180,760); editor.show(); app.processEvents()
        actions=editor.pending_description_actions_panel
        txt_button=editor.remove_pending_description_from_training_txt_button
        metadata_button=editor.remove_pending_description_from_metadata_button
        assert actions.isVisible()
        assert not editor.confirm_description_suggestions.isEnabled()
        assert not txt_button.isVisible() and not metadata_button.isVisible()
        assert not editor.ignore_button.isVisible()
        rows={editor.description_suggestions.topLevelItem(i).text(0):
              editor.description_suggestions.topLevelItem(i)
              for i in range(editor.description_suggestions.topLevelItemCount())}
        assert set(rows)=={ai,txt,metadata}
        output=os.environ.get("COLLECTIGEN_DESCRIPTION_ACTION_VISUAL_DIR")
        if output:
            directory=Path(output); directory.mkdir(parents=True,exist_ok=True)
        for value in (ai,txt,metadata):
            editor.description_suggestions.clearSelection()
            rows[value].setSelected(True); app.processEvents()
            assert editor.confirm_description_suggestions.isEnabled()
            assert txt_button.isVisible()==(value==txt)
            assert metadata_button.isVisible()==(value==metadata)
            assert editor.ignore_button.isVisible()
            if output and value==metadata:
                assert editor.grab().save(str(directory/f"{theme}-source.png"))
        rows[txt].setSelected(True); app.processEvents()
        assert not txt_button.isVisible() and not metadata_button.isVisible()
        if output:
            assert editor.grab().save(str(directory/f"{theme}-pending.png"))
        pending_height=editor.pending_descriptions_group.height()
        for row in rows.values():row.setSelected(True)
        editor._dismiss_selected_description_suggestions(); app.processEvents()
        assert editor.description_suggestion_empty.isVisible()
        assert not actions.isVisible()
        assert not editor.description_suggestion_status.isVisible()
        assert editor.pending_descriptions_group.height()<pending_height/2
        assert editor.prose.toPlainText()==confirmed
        assert editor.size().width()==1180 and editor.size().height()==760
        assert editor.prose.height()>300
        assert editor.save_button.isVisible()
        if output:
            assert editor.grab().save(str(directory/f"{theme}-empty.png"))
            import hashlib,json,subprocess,version
            root=Path(__file__).resolve().parents[1]
            inputs=("qt_app/image_data_editor.py","qt_app/tag_editor.py","tests/test_setup_polish.py")
            visual_report={
                "viewport":[1180,760],"application_version":version.APP_TITLE,
                "git_revision":subprocess.check_output(["git","rev-parse","HEAD"],cwd=root,text=True).strip(),
                "source_hashes":{name:hashlib.sha256((root/name).read_bytes()).hexdigest() for name in inputs},
                "runner_hash":hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                "captures":[str(directory/f"{theme}-{state}.png") for state in ("source","pending","empty")],
            }
            (directory/f"{theme}-report.json").write_text(json.dumps(visual_report,indent=2),encoding="utf-8")
        monkeypatch.setattr(editor,"_global_ignored_descriptions",lambda:["An ignored description."])
        editor._refresh_ignored_items()
        editor.tabs.setCurrentWidget(editor.ignored_tab)
        assert editor.global_ignores_button.isVisible()
        assert not record.sidecar_path.exists()
    finally:
        editor.done(QDialog.Rejected); app.processEvents()
        app.setPalette(old_palette); app.setStyleSheet(old_style); app.setFont(old_font)


def test_image_editor_replaces_or_keeps_confirmed_descriptions_explicitly(
    monkeypatch,tmp_path,
):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    monkeypatch.setattr(
        "qt_app.image_data_editor.MetadataSyncService.is_available",
        lambda _self:False,
    )
    from PySide6.QtWidgets import QApplication,QDialog,QGroupBox,QPushButton,QTextEdit
    from core import AIEvidence,CharacterDatabase,ImageRecord,TagDatabase
    import qt_app.image_data_editor as editor_module

    app=QApplication.instance() or QApplication([])
    monkeypatch.setattr(
        editor_module,"CATEGORIES_PATH",tmp_path/"categories.json",
    )
    old="A woman with green hair poses with swords."
    proposed=[
        "An anime-style woman with short green hair looks toward the viewer.",
        "She wears a green kimono-style top with a red sash.",
        "Three swords are secured at her waist against a plain white background.",
    ]
    knowledge=TagDatabase(tmp_path/"tags.json")
    characters=CharacterDatabase(tmp_path/"characters")
    characters.load()

    def make_editor(name):
        image=tmp_path/f"{name}.png"
        image.write_bytes(b"not a rendered preview")
        record=ImageRecord(image)
        record.annotation.plain_language=[old]
        record.annotation.ai_evidence=[AIEvidence(
            model_id="captioner",
            kind="plain_language",
            plain_language=" ".join(proposed),
            raw_output={"generated_text":" ".join(proposed)},
        )]
        record.modified=True
        record.save_sidecar(force=True)
        editor=editor_module.ImageDataEditor(
            ImageRecord(image),knowledge=knowledge,characters=characters,
            allow_ai=False,image_knowledge_only=True,
        )
        editor.show()
        app.processEvents()
        for index in range(editor.description_suggestions.topLevelItemCount()):
            editor.description_suggestions.topLevelItem(index).setSelected(True)
        app.processEvents()
        return image,editor

    replace_image,replace_editor=make_editor("replace")
    try:
        assert replace_editor.confirm_description_suggestions.text()=="Use Selected…"
        before=replace_editor.record.sidecar_path.read_bytes()
        dialog_state={}

        def edit_combined(dialog):
            dialog_state["groups"]=[
                group.title() for group in dialog.findChildren(QGroupBox)
            ]
            new_text=dialog.findChild(QTextEdit,"newSelectedDescriptions")
            current_text=dialog.findChild(QTextEdit,"currentConfirmedDescriptions")
            draft=dialog.findChild(QTextEdit,"confirmedDescriptionDraft")
            dialog_state["new"]=new_text.toPlainText().splitlines()
            dialog_state["current"]=current_text.toPlainText().splitlines()
            draft.setPlainText(
                "A combined confirmed description.\nIt retains useful new detail."
            )
            next(
                button for button in dialog.findChildren(QPushButton)
                if button.text()=="Use Edited Result"
            ).click()
            return QDialog.Accepted

        monkeypatch.setattr(QDialog,"exec",edit_combined)
        assert replace_editor._choose_description_use([old],proposed)==(
            "combined",
            ["A combined confirmed description.","It retains useful new detail."],
        )
        assert dialog_state=={
            "groups":[
                "New Selected Descriptions (3)",
                "Current Confirmed Descriptions (1)",
                "Confirmed Result (Editable)",
            ],
            "new":proposed,
            "current":[old],
        }
        comparison={}

        def choose_replace(current,selected):
            comparison["current"]=list(current)
            comparison["selected"]=list(selected)
            return "replace"

        replace_editor._choose_description_use=choose_replace
        replace_editor._confirm_selected_description_suggestions()
        app.processEvents()

        assert comparison=={"current":[old],"selected":proposed}
        assert replace_editor._descriptions(
            replace_editor.prose.toPlainText(),
        )==proposed
        assert old not in replace_editor.prose.toPlainText()
        assert replace_editor.tabs.currentWidget() is replace_editor.image_data_tab
        assert not hasattr(replace_editor,"review_findings_tab")
        assert not replace_editor.record.annotation.ai_evidence[0].decisions
        assert replace_editor.record.sidecar_path.read_bytes()==before
        edited=[*proposed[:-1],"Three swords are secured at her waist."]
        replace_editor.prose.setPlainText("\n".join(edited))
        assert replace_editor._save_record()
        reloaded=ImageRecord(replace_image)
        assert reloaded.annotation.plain_language==edited
        assert reloaded.annotation.ai_evidence[0].plain_language==" ".join(proposed)
        assert reloaded.annotation.ai_evidence[0].decisions[
            "plain_language"
        ]=="accepted"
        assert not replace_editor.has_unsaved_changes()
    finally:
        replace_editor.done(QDialog.Rejected)
        app.processEvents()

    keep_image,keep_editor=make_editor("keep")
    try:
        before=keep_editor.record.sidecar_path.read_bytes()
        keep_editor._choose_description_use=lambda _current,_selected:""
        keep_editor._confirm_selected_description_suggestions()
        assert keep_editor._descriptions(keep_editor.prose.toPlainText())==[old]
        assert not keep_editor.pending_dismissed_descriptions
        assert keep_editor.record.sidecar_path.read_bytes()==before

        keep_editor._choose_description_use=lambda _current,_selected:"keep"
        keep_editor._confirm_selected_description_suggestions()
        app.processEvents()
        assert keep_editor._descriptions(keep_editor.prose.toPlainText())==[old]
        assert set(keep_editor.pending_dismissed_descriptions)=={
            editor_module.normalize_plain_language_exclusion(value)
            for value in proposed
        }
        assert not keep_editor.record.annotation.ai_evidence[0].decisions
        assert keep_editor.record.sidecar_path.read_bytes()==before
        assert keep_editor._save_record()
        reloaded=ImageRecord(keep_image)
        assert reloaded.annotation.plain_language==[old]
        assert reloaded.annotation.ai_evidence[0].decisions[
            "plain_language"
        ]=="dismissed"
    finally:
        keep_editor.done(QDialog.Rejected)
        app.processEvents()


def test_image_editor_used_as_edited_resolves_exact_sources_until_they_change(
    monkeypatch,tmp_path,
):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    monkeypatch.setattr(
        "qt_app.image_data_editor.MetadataSyncService.is_available",
        lambda _self:False,
    )
    from PySide6.QtWidgets import QApplication,QDialog
    from core import AIEvidence,CharacterDatabase,ImageRecord,TagDatabase
    import qt_app.image_data_editor as editor_module

    app=QApplication.instance() or QApplication([])
    monkeypatch.setattr(
        editor_module,"CATEGORIES_PATH",tmp_path/"categories.json",
    )
    image=tmp_path/"used-edited.png"
    image.write_bytes(b"not a rendered preview")
    old="A woman with green hair poses with swords."
    finding="The green-haired woman poses with three swords."
    record=ImageRecord(image)
    record.annotation.plain_language=[old]
    record.annotation.source["source_fingerprints"]={
        "txt":{"sha256":"a"*64},
        "metadata":{
            "reader_version":2,"input":{"sha256":"b"*64},
        },
    }
    record.annotation.source["candidate_findings"]=[{
        "kind":"description","value":finding,
        "sources":["TXT caption","Image metadata"],
    }]
    record.annotation.ai_evidence=[AIEvidence(
        id="ai_caption_original",model_id="captioner",
        kind="plain_language",plain_language=finding,
        raw_output={"generated_text":finding},
    )]
    record.modified=True
    record.save_sidecar(force=True)
    knowledge=TagDatabase(tmp_path/"tags.json")
    characters=CharacterDatabase(tmp_path/"characters")
    characters.load()

    editor=editor_module.ImageDataEditor(
        ImageRecord(image),knowledge=knowledge,characters=characters,
        allow_ai=False,image_knowledge_only=True,
    )
    editor.show(); app.processEvents()
    try:
        assert editor.description_suggestions.topLevelItemCount()==1
        row=editor.description_suggestions.topLevelItem(0)
        assert row.text(1)=="TXT + Metadata + captioner"
        assert row.text(2)=="Alternative wording"
        row.setSelected(True)
        before=editor.record.sidecar_path.read_bytes()
        editor._choose_description_use=lambda _current,_selected:(
            "combined",["An edited description retains the reviewed details."],
        )
        editor._confirm_selected_description_suggestions()
        assert len(editor.pending_used_as_edited_targets)==3
        assert editor.record.sidecar_path.read_bytes()==before
        assert editor._save_record()
    finally:
        editor.done(QDialog.Rejected)
        app.processEvents()

    reloaded=ImageRecord(image)
    decisions=reloaded.annotation.source["finding_decisions"]
    assert {item["source"] for item in decisions}=={
        "TXT caption","Image metadata","captioner",
    }
    assert {item["decision"] for item in decisions}=={"used_as_edited"}
    assert reloaded.annotation.source["candidate_findings"][0]["value"]==finding
    assert reloaded.annotation.ai_evidence[0].raw_output=={
        "generated_text":finding,
    }

    reloaded.annotation.plain_language=["A final manually corrected description."]
    reloaded.modified=True
    reloaded.save_sidecar(force=True)
    unchanged=editor_module.ImageDataEditor(
        ImageRecord(image),knowledge=knowledge,characters=characters,
        allow_ai=False,image_knowledge_only=True,
    )
    unchanged.show(); app.processEvents()
    try:
        assert unchanged.description_suggestions.topLevelItemCount()==0
    finally:
        unchanged.done(QDialog.Rejected)
        app.processEvents()

    changed=ImageRecord(image)
    changed.annotation.source["source_fingerprints"]["txt"]["sha256"]="c"*64
    changed.modified=True
    changed.save_sidecar(force=True)
    reopened=editor_module.ImageDataEditor(
        ImageRecord(image),knowledge=knowledge,characters=characters,
        allow_ai=False,image_knowledge_only=True,
    )
    reopened.show(); app.processEvents()
    try:
        assert reopened.description_suggestions.topLevelItemCount()==1
        row=reopened.description_suggestions.topLevelItem(0)
        assert row.text(0)==finding
        assert row.text(1)=="TXT"
    finally:
        reopened.done(QDialog.Rejected)
        app.processEvents()


def test_image_editor_confirmed_chip_details_and_dismissed_findings_round_trip(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    from core import AIEvidence,CharacterDatabase,ImageRecord,ImageWorkflowStateService,TagDatabase
    import qt_app.image_data_editor as editor_module

    app=QApplication.instance() or QApplication([])
    monkeypatch.setattr(editor_module,"CATEGORIES_PATH",tmp_path/"categories.json")
    image=tmp_path/"sample.png"; image.write_bytes(b"not a rendered preview")
    record=ImageRecord(image)
    record.annotation.global_tags["subject"]=["solo"]
    record.annotation.source["candidate_findings"]=[
        {"kind":"tag","value":"blue eyes","sources":["Cached source"]},
        {"kind":"description","value":"A person smiles.","sources":["Cached source"]},
    ]
    record.annotation.ai_evidence=[
        AIEvidence(
            model_id="tagger",
            kind="sdxl_tags",
            tags=[{"tag":"blue eyes","confidence":0.9}],
            decisions={},
        ),
        AIEvidence(
            model_id="captioner",
            kind="plain_language",
            plain_language="A person smiles.",
            decisions={},
        ),
    ]
    knowledge=TagDatabase(tmp_path/"tags.json")
    knowledge.add_known_tag("solo",category="subject_count")
    knowledge.add_known_tag("blue eyes",category="appearance_body")
    characters=CharacterDatabase(tmp_path/"characters"); characters.load()
    editor=editor_module.ImageDataEditor(
        record,
        knowledge=knowledge,
        characters=characters,
        allow_ai=False,
        image_knowledge_only=True,
    )
    editor.show(); app.processEvents()
    try:
        editor.tabs.setCurrentWidget(editor.image_data_tab)
        app.processEvents()
        chip=editor.tag_chips._chips[0]
        requested=[]
        editor.edit_tag_requested.connect(
            lambda stable_id,source:requested.append((stable_id,source))
        )
        QTest.mouseDClick(chip,Qt.LeftButton); app.processEvents()
        chip.setFocus(); QTest.keyClick(chip,Qt.Key_Return); app.processEvents()
        actions=chip.details_actions_menu().actions()
        assert [action.text() for action in actions]==["Open Tag Details\u2026"]
        actions[0].trigger()
        assert requested==[(knowledge.find("solo").id,editor)]*3
        assert chip.remove_button.isVisible()
        assert editor.image_data_tab.isAncestorOf(editor.pending_tags_group)
        assert editor.description_tab.isAncestorOf(
            editor.pending_descriptions_group
        )
        assert not hasattr(editor,"review_findings_tab")

        assert editor.dismiss_suggestions.text()=="Decide Later"
        editor.pending_tag_chips._chips[0].selection_requested.emit(
            "blue eyes",Qt.NoModifier
        )
        editor.description_suggestions.topLevelItem(0).setSelected(True)
        editor._dismiss_selected_suggestions(); app.processEvents()
        assert set(editor.pending_dismissed_tags)=={"blue eyes"}
        assert set(editor.pending_dismissed_descriptions)=={"a person smiles"}
        assert editor.pending_ignored_tags=={}
        assert editor.pending_ignored_descriptions=={}
        assert record.annotation.source.get("rejected_tags",[])==[]
        assert record.annotation.source.get("rejected_descriptions",[])==[]
        assert all(not evidence.decisions for evidence in record.annotation.ai_evidence)
        assert not editor.pending_tag_chips._chips
        assert editor.description_suggestions.topLevelItemCount()==0
        assert {
            editor.ignored_items.topLevelItem(index).text(1)
            for index in range(editor.ignored_items.topLevelItemCount())
        }=={
            "Decide Later SDXL Tag",
            "Decide Later Plain Language Description",
        }
        assert editor.has_unsaved_changes()

        assert editor._save_record()
        assert record.annotation.source.get("candidate_findings",[])==[
            {"kind":"tag","value":"blue eyes","sources":["Cached source"]},
            {
                "kind":"description","value":"A person smiles.",
                "sources":["Cached source"],
            },
        ]
        assert record.annotation.source.get("rejected_tags",[])==[]
        assert record.annotation.source.get("rejected_descriptions",[])==[]
        assert record.annotation.ai_evidence[0].decisions["blue eyes"]=="dismissed"
        assert record.annotation.ai_evidence[1].decisions["plain_language"]=="dismissed"
        assert {
            (item["kind"],item["value"])
            for item in record.annotation.source["dismissed_findings"]
        }=={
            ("tag","blue eyes"),
            ("description","A person smiles."),
        }
        assert ImageWorkflowStateService(knowledge)._pending_findings(record)==(False,False)

        new_evidence=[
            AIEvidence(
                model_id="tagger",
                kind="sdxl_tags",
                tags=[{"tag":"blue eyes","confidence":0.95}],
                decisions={},
            ),
            AIEvidence(
                model_id="captioner",
                kind="plain_language",
                plain_language="A person smiles.",
                decisions={},
            ),
        ]
        record.annotation.ai_evidence.extend(new_evidence)
        assert ImageWorkflowStateService(knowledge)._pending_findings(record)==(True,False)
        reopened=editor_module.ImageDataEditor(
            record,
            knowledge=knowledge,
            characters=characters,
            allow_ai=False,
            image_knowledge_only=True,
        )
        assert len(reopened.pending_tag_chips._chips)==1
        assert reopened.description_suggestions.topLevelItemCount()==1
        reopened.close(); app.processEvents()
        del record.annotation.ai_evidence[-len(new_evidence):]

        sidecar_before_restore=record.sidecar_path.read_bytes()
        for index in range(editor.ignored_items.topLevelItemCount()):
            editor.ignored_items.topLevelItem(index).setSelected(True)
        editor._restore_selected_ignores(); app.processEvents()
        assert editor.pending_restored_dismissed_tags=={"blue eyes"}
        assert editor.pending_restored_dismissed_descriptions=={"a person smiles"}
        assert len(editor.pending_tag_chips._chips)==1
        assert editor.description_suggestions.topLevelItemCount()==1
        assert record.sidecar_path.read_bytes()==sidecar_before_restore

        assert editor._save_record()
        assert "dismissed_findings" not in record.annotation.source
        assert "blue eyes" not in record.annotation.ai_evidence[0].decisions
        assert "plain_language" not in record.annotation.ai_evidence[1].decisions
        assert ImageWorkflowStateService(knowledge)._pending_findings(record)==(True,True)
    finally:
        editor._confirm_discard=lambda:True
        editor.close(); app.processEvents()


def test_image_editor_merges_durable_multi_model_tag_attribution(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from core import AIEvidence,CharacterDatabase,ImageRecord,TagDatabase
    import qt_app.image_data_editor as editor_module

    app=QApplication.instance() or QApplication([])
    monkeypatch.setattr(editor_module,"CATEGORIES_PATH",tmp_path/"categories.json")
    image=tmp_path/"multi-model.png"; image.write_bytes(b"synthetic")
    record=ImageRecord(image)
    record.annotation.ai_evidence=[
        AIEvidence(
            id="ai_tagger_a",model_id="test/tagger-a",kind="sdxl_tags",
            observed_tags=[
                {"tag":"blue eyes","confidence":.91},
                {"tag":"solo","confidence":.88},
            ],
            tags=[
                {"tag":"blue eyes","confidence":.91},
                {"tag":"solo","confidence":.88},
            ],
        ),
        AIEvidence(
            id="ai_tagger_b",model_id="test/tagger-b",kind="sdxl_tags",
            observed_tags=[
                {"tag":"blue eyes","confidence":.90},
                {"tag":"smile","confidence":.87},
            ],
            tags=[
                {"tag":"blue eyes","confidence":.90},
                {"tag":"smile","confidence":.87},
            ],
        ),
    ]
    record.modified=True; record.save_sidecar(force=True)
    knowledge=TagDatabase(tmp_path/"tags.json")
    for value in ("blue eyes","solo","smile"):
        knowledge.add_known_tag(value,category="appearance")
    characters=CharacterDatabase(tmp_path/"characters"); characters.load()
    editor=editor_module.ImageDataEditor(
        ImageRecord(image),knowledge=knowledge,characters=characters,
        allow_ai=False,image_knowledge_only=True,
    )
    try:
        shared=editor._suggested[("tag","blue eyes")]
        assert shared["source"]=="test/tagger-a, test/tagger-b"
        assert shared["evidence_ids"]==["ai_tagger_a","ai_tagger_b"]
        assert [item["source"] for item in shared["attributions"]]==[
            "test/tagger-a","test/tagger-b",
        ]
        assert editor._suggested[("tag","solo")]["source"]=="test/tagger-a"
        assert editor._suggested[("tag","smile")]["source"]=="test/tagger-b"
    finally:
        editor.close(); app.processEvents()


def test_image_editor_canonicalizes_alias_findings_and_bounds_review_window(
    monkeypatch,tmp_path,
):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtCore import QSize
    from PySide6.QtWidgets import QApplication
    from core import (
        AIEvidence,CharacterDatabase,ImageRecord,TagAliasChange,
        TagAliasRelationshipService,TagDatabase,TagSemanticRelationshipService,
    )
    import qt_app.image_data_editor as editor_module

    app=QApplication.instance() or QApplication([])
    monkeypatch.setattr(
        editor_module,"CATEGORIES_PATH",tmp_path/"categories.json"
    )
    knowledge=TagDatabase(tmp_path/"tags.json")
    canonical=knowledge.add_known_tag(
        "star butterfly (star vs the forces of evil)",
        category="character_identity",
    )
    alias="star (star vs the forces of evil)"
    knowledge.save()
    TagAliasRelationshipService(
        knowledge,
        default_path=tmp_path/"defaults"/"relationships.json",
        user_path=tmp_path/"user"/"relationships.json",
    ).apply((TagAliasChange(
        canonical.id,(alias,),source="synthetic_test",
        reason="Exercise canonical pending-finding display",
    ),),backup_root=tmp_path/"backups")
    semantic_service=TagSemanticRelationshipService(
        knowledge,
        default_path=tmp_path/"defaults"/"relationships.json",
        user_path=tmp_path/"user"/"relationships.json",
    )
    related_service=editor_module.RelatedTagSuggestionService
    monkeypatch.setattr(
        editor_module,"RelatedTagSuggestionService",
        lambda tags,categories,characters,**_kwargs:related_service(
            tags,categories,characters,
            semantic_relationships=semantic_service,
        ),
    )
    engine=Mock(rules=())
    engine.is_evidence_rejected.return_value=False
    engine.conflict_warnings.return_value=[]
    engine.conflicts_for_tags.return_value=[]
    engine.conflicts=None
    monkeypatch.setattr(editor_module,"active_automation_engine",lambda *_:engine)
    assert knowledge.find(alias).id==canonical.id
    characters=CharacterDatabase(tmp_path/"characters"); characters.load()

    confirmed_image=tmp_path/"confirmed.png"
    confirmed_image.write_bytes(b"not a rendered preview")
    confirmed=ImageRecord(confirmed_image)
    # Simulate an image saved before the tag's preferred name changed. The
    # stable identity must drive the live display without rewriting the raw
    # Image Knowledge snapshot until the user chooses the bulk update path.
    confirmed.annotation.sdxl_tags=[alias]
    confirmed.annotation.tag_identities={
        editor_module.normalize_tag(alias):canonical.id,
    }
    confirmed.annotation.source["candidate_findings"]=[
        {
            "kind":"tag","value":alias,"sources":["Image metadata"],
        },
        *(
            {
                "kind":"description",
                "value":f"Reviewable description number {index}.",
                "sources":["Image metadata"],
            }
            for index in range(10)
        ),
    ]
    confirmed.annotation.ai_evidence=[AIEvidence(
        model_id="example/tagger",
        kind="sdxl_tags",
        tags=[{"tag":alias,"confidence":0.9}],
        decisions={},
    )]
    editor=editor_module.ImageDataEditor(
        confirmed,knowledge=knowledge,characters=characters,allow_ai=False,
        image_knowledge_only=True,
    )
    initial_size=editor.size()
    editor.show(); app.processEvents()
    screen=editor.screen() or QApplication.primaryScreen()
    try:
        assert not editor.pending_tag_chips._chips
        assert [
            chip.value for chip in editor.tag_chips._chips
        ]==[canonical.display]
        assert confirmed.annotation.sdxl_tags==[alias]
        assert confirmed.annotation.source["candidate_findings"][0]["value"]==alias
        assert not hasattr(editor,"review_findings_tab")
        assert not hasattr(editor,"review_findings_content")
        assert editor.suggestion_status.isVisibleTo(editor)
        assert not hasattr(editor,"clear_confirmed_button")
        if screen is not None:
            expected=editor_module.bounded_window_size(
                screen.availableGeometry(),QSize(1180,760),
            )
            assert initial_size==expected
            available=screen.availableGeometry()
            frame=editor.frameGeometry()
            assert frame.top()>=available.top()
            assert frame.bottom()<=available.bottom()
        minimum=editor.minimumSizeHint()
        assert minimum.width()<=1232 and minimum.height()<=624
        assert editor.save_button.isVisible()
        editor.resize(editor.width(),624); app.processEvents()
        assert editor.height()==624
        assert editor.description_tab.isAncestorOf(
            editor.description_suggestions
        )
        assert editor.tabs.tabText(
            editor.tabs.indexOf(editor.description_tab)
        )=="Descriptions (10 to review)"
        assert not hasattr(editor,"review_findings_tab")
        monkeypatch.setattr(editor,"_attention_animation_enabled",lambda:False)
        editor._update_attention_animation(); app.processEvents()
        assert not editor._attention_timer.isActive()
        assert editor.tabs.tabText(
            editor.tabs.indexOf(editor.description_tab)
        )=="Descriptions (10 to review)"
    finally:
        editor.close(); app.processEvents()
    TagAliasRelationshipService(
        knowledge,
        default_path=tmp_path/"defaults"/"relationships.json",
        user_path=tmp_path/"user"/"relationships.json",
    )
    assert knowledge.find(alias).id==canonical.id

    pending_image=tmp_path/"pending.png"
    pending_image.write_bytes(b"not a rendered preview")
    pending=ImageRecord(pending_image)
    pending.annotation.source["candidate_findings"]=[{
        "kind":"tag","value":alias,"sources":["Image metadata"],
    }]
    editor=editor_module.ImageDataEditor(
        pending,knowledge=knowledge,characters=characters,allow_ai=False,
        image_knowledge_only=True,
    )
    try:
        assert [
            chip.value for chip in editor.pending_tag_chips._chips
        ]==[canonical.display]
    finally:
        editor.close(); app.processEvents()


def test_image_editor_typed_finding_chips_preserve_conflict_selection_and_drop(
    monkeypatch,tmp_path,
):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtCore import QPointF,Qt
    from PySide6.QtGui import QDropEvent
    from PySide6.QtWidgets import QApplication
    from core import CharacterDatabase,ImageRecord,TagDatabase
    import qt_app.image_data_editor as editor_module

    class ConflictEngine:
        def __init__(self):
            self.conflicts=SimpleNamespace(rules=(
                SimpleNamespace(tags=("safe","questionable")),
            ))

        @staticmethod
        def _matches(values):
            keys={str(value).casefold() for value in values}
            if {"safe","questionable"}.issubset(keys):
                return (SimpleNamespace(
                    message="Rating conflict: safe, questionable.",
                    found_tags=("safe","questionable"),
                ),)
            return ()

        def conflicts_for_tags(self,_image,values):
            return self._matches(values)

        def introduced_conflicts(self,_image,before,after):
            baseline={item.message for item in self._matches(before)}
            return tuple(
                item for item in self._matches(after)
                if item.message not in baseline
            )

        def conflict_warnings(self,image,before,after):
            return [
                item.message
                for item in self.introduced_conflicts(image,before,after)
            ]

        @staticmethod
        def is_evidence_rejected(_value):
            return False

    app=QApplication.instance() or QApplication([])
    monkeypatch.setattr(editor_module,"CATEGORIES_PATH",tmp_path/"categories.json")
    image=tmp_path/"typed-findings.png"
    image.write_bytes(b"not a rendered preview")
    record=ImageRecord(image)
    record.annotation.sdxl_tags=["safe"]
    record.annotation.source["candidate_findings"]=[
        {"kind":"tag","value":"questionable","sources":["Image metadata"]},
        {"kind":"tag","value":"blue eyes","sources":["TXT caption"]},
        {
            "kind":"description","value":"A person smiles.",
            "sources":["Image metadata"],
        },
    ]
    knowledge=TagDatabase(tmp_path/"tags.json")
    for value,category in (
        ("safe","rating"),("questionable","rating"),
        ("blue eyes","appearance_body"),
    ):
        knowledge.add_known_tag(value,category=category)
    characters=CharacterDatabase(tmp_path/"characters"); characters.load()
    editor=editor_module.ImageDataEditor(
        record,knowledge=knowledge,characters=characters,allow_ai=False,
        image_knowledge_only=True,
    )
    editor.automation_engine=ConflictEngine()
    editor._refresh_tag_lists(); editor._refresh_suggestions()
    editor.show(); app.processEvents()
    try:
        assert {
            chip.value for chip in editor.pending_tag_chips._chips
        }=={"blue eyes","questionable"}
        assert editor.description_suggestions.topLevelItemCount()==1
        assert "Conflicts / Ownership"==editor.pending_tag_filter.itemText(2)
        assert "Rating conflict" in editor.pending_tag_conflict_status.text()
        pending_conflict=editor.pending_tag_chips._chips[
            editor.pending_tag_chips.index_of("questionable")
        ]
        assert pending_conflict.state_mark.text()=="⚠"
        assert "Conflict needing review" in pending_conflict.accessibleName()
        editor.pending_tag_chips.focus_tag("blue eyes"); app.processEvents()
        editor._refresh_suggestions(); app.processEvents()
        assert QApplication.focusWidget() is editor.pending_tag_chips._chips[
            editor.pending_tag_chips.index_of("blue eyes")
        ]

        questionable=editor.pending_tag_chips._chips[
            editor.pending_tag_chips.index_of("questionable")
        ]
        questionable.selection_requested.emit(
            questionable.value,Qt.NoModifier
        )
        editor.pending_tag_filter.setCurrentIndex(
            editor.pending_tag_filter.findData("clear")
        )
        app.processEvents()
        assert editor._selected_pending_tag_values()==()
        assert not editor.confirm_tag_suggestions.isEnabled()

        editor.pending_tag_filter.setCurrentIndex(
            editor.pending_tag_filter.findData("conflicts")
        )
        app.processEvents()
        questionable=editor.pending_tag_chips._chips[0]
        monkeypatch.setattr(
            editor,"_confirm_diagnostic_tag_conflicts",
            lambda warnings:bool(warnings),
        )
        mime=questionable._drag_mime_data()
        drop=QDropEvent(
            QPointF(4,4),Qt.MoveAction,mime,
            Qt.LeftButton,Qt.NoModifier,
        )
        editor.tag_chips.dropEvent(drop); app.processEvents()
        assert drop.isAccepted()
        assert "questionable" in editor.current_tags
        assert ("tag","questionable") not in editor._suggested
        assert editor._conflicts_for_tags(
            editor._current_confirmed_tags()
        )
        assert "Rating conflict" in editor.confirmed_conflict_status.toolTip()
        assert editor.show_confirmed_conflicts_button.isVisible()
        assert "conflict" in editor.tabs.tabText(
            editor.tabs.indexOf(editor.image_data_tab)
        )
        editor.show_confirmed_conflicts_button.click()
        app.processEvents()
        assert {
            chip.value for chip in editor.tag_chips._chips
        }=={"safe","questionable"}
        assert all(
            chip.state_mark.text()=="⚠" for chip in editor.tag_chips._chips
        )
        assert all(
            "Conflict needing review" in chip.accessibleName()
            for chip in editor.tag_chips._chips
        )
    finally:
        editor._confirm_discard=lambda:True
        editor.close(); app.processEvents()


def test_image_editor_exact_entry_resolves_or_creates_reusable_identity_first(
    monkeypatch,tmp_path,
):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from core import CharacterDatabase,ImageRecord,TagDatabase
    import qt_app.image_data_editor as editor_module

    app=QApplication.instance() or QApplication([])
    monkeypatch.setattr(editor_module,"CATEGORIES_PATH",tmp_path/"categories.json")
    image=tmp_path/"tag-creation.png"
    image.write_bytes(b"not a rendered preview")
    record=ImageRecord(image)
    knowledge=TagDatabase(tmp_path/"tags.json")
    characters=CharacterDatabase(tmp_path/"characters"); characters.load()
    editor=editor_module.ImageDataEditor(
        record,knowledge=knowledge,characters=characters,allow_ai=False,
        image_knowledge_only=True,
    )
    requested=[]
    editor.create_tag_requested.connect(
        lambda name,source:requested.append((name,source))
    )
    monkeypatch.setattr(
        editor_module.QInputDialog,"getText",
        lambda *_args,**_kwargs:pytest.fail("Creation should open the shared form directly"),
    )
    editor._create_reusable_tag()
    assert requested==[("",editor)]
    assert "reusable example" not in editor.current_tags
    assert not record.sidecar_path.exists()

    created=knowledge.add_known_tag(
        "reusable example",category="uncategorized"
    )
    assert editor.complete_system_tag_creation(created.id)
    assert "reusable example" in editor.current_tags
    assert not record.sidecar_path.exists()

    editor.add_exact_tags_button.click()
    assert not editor.new_tag_panel.isHidden()
    editor.new_tag.setText("new exact example")
    editor._add_exact_tag()
    assert "new exact example" in editor.current_tags
    resolved=knowledge.find("new exact example")
    assert resolved is not None
    assert resolved.category=="uncategorized"
    assert resolved.provenance[-1]["source"]=="image_editor_confirmation"
    assert knowledge.path.is_file()
    assert not record.sidecar_path.exists()
    editor._refresh_tag_lists()
    resolved_chip=editor.tag_chips._chips[
        editor.tag_chips.index_of("new exact example")
    ]
    assert resolved_chip.stable_id==resolved.id
    assert resolved_chip.image_actions_menu().actions()[0].text()=="Open Tag Details\u2026"
    editor._confirm_discard=lambda:True
    editor.close(); app.processEvents()


def test_image_editor_restores_removed_identity_and_resumes_create_and_paste(
    monkeypatch,tmp_path,
):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from core import CharacterDatabase,ImageRecord,TagDatabase
    import qt_app.image_data_editor as editor_module
    import qt_app.tag_identity_review as review_module

    app=QApplication.instance() or QApplication([])
    monkeypatch.setattr(editor_module,"CATEGORIES_PATH",tmp_path/"categories.json")
    image=tmp_path/"removed-tag.png"; image.write_bytes(b"not a rendered preview")
    record=ImageRecord(image); knowledge=TagDatabase(tmp_path/"tags.json")
    removed=[
        knowledge.add_known_tag(value,category="character_identity")
        for value in ("removed create path","removed paste path")
    ]
    for item in removed:
        knowledge.tags.pop(item.id); knowledge.removed_tag_ids.add(item.id)
    knowledge._rebuild_lookup()
    recovery={item.id:item for item in removed}
    monkeypatch.setattr(
        review_module,"shipped_removed_identity_record",
        lambda stable_id:recovery.get(stable_id),
    )
    monkeypatch.setattr(
        review_module,"confirm_removed_identity_restoration",
        lambda *_args,**_kwargs:True,
    )
    characters=CharacterDatabase(tmp_path/"characters"); characters.load()
    editor=editor_module.ImageDataEditor(
        record,knowledge=knowledge,characters=characters,allow_ai=False,
        image_knowledge_only=True,
    )
    try:
        editor._request_reusable_tag_creation("removed create path")
        added=editor._stage_add_tags_batch(("removed paste path",))

        assert added==("removed paste path",)
        assert set(editor.current_tags)=={
            "removed create path","removed paste path",
        }
        assert all(knowledge.find(item.display).id==item.id for item in removed)
        assert all(item.id not in knowledge.removed_tag_ids for item in removed)
        assert all(
            knowledge.find(item.display).provenance[-1]["source"]
            =="image_editor_confirmation"
            for item in removed
        )
        assert not record.sidecar_path.exists()
    finally:
        editor._confirm_discard=lambda:True
        editor.close(); app.processEvents()


def test_image_editor_conflict_replace_is_one_undoable_staged_edit(
    monkeypatch,tmp_path,
):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from core import CharacterDatabase,ImageRecord,TagDatabase
    import qt_app.image_data_editor as editor_module

    class ConflictEngine:
        conflicts=SimpleNamespace(rules=(
            SimpleNamespace(tags=("safe","questionable")),
        ))

        @staticmethod
        def _matches(values):
            keys={str(value).casefold() for value in values}
            if {"safe","questionable"}.issubset(keys):
                return (SimpleNamespace(
                    message="Rating conflict: safe, questionable.",
                    found_tags=("safe","questionable"),
                ),)
            return ()

        def conflicts_for_tags(self,_image,values):
            return self._matches(values)

        def introduced_conflicts(self,_image,before,after):
            baseline={item.message for item in self._matches(before)}
            return tuple(
                item for item in self._matches(after)
                if item.message not in baseline
            )

        def conflict_warnings(self,image,before,after):
            return [
                item.message
                for item in self.introduced_conflicts(image,before,after)
            ]

        @staticmethod
        def is_evidence_rejected(_value):
            return False

    app=QApplication.instance() or QApplication([])
    monkeypatch.setattr(
        editor_module,"CATEGORIES_PATH",tmp_path/"categories.json"
    )
    image=tmp_path/"replace-conflict.png"
    image.write_bytes(b"not a rendered preview")
    record=ImageRecord(image)
    record.annotation.sdxl_tags=["safe"]
    record.annotation.source["candidate_findings"]=[{
        "kind":"tag","value":"questionable","sources":["Image metadata"],
    }]
    knowledge=TagDatabase(tmp_path/"tags.json")
    knowledge.add_known_tag("safe",category="rating")
    knowledge.add_known_tag("questionable",category="rating")
    characters=CharacterDatabase(tmp_path/"characters"); characters.load()
    editor=editor_module.ImageDataEditor(
        record,knowledge=knowledge,characters=characters,allow_ai=False,
        image_knowledge_only=True,
    )
    editor.automation_engine=ConflictEngine()
    editor._refresh_tag_lists(); editor._refresh_suggestions()
    contexts=[]

    def replace(_warnings):
        contexts.append(dict(editor._diagnostic_conflict_context))
        return "replace"

    monkeypatch.setattr(
        editor,"_confirm_diagnostic_tag_conflicts",replace,
    )
    try:
        editor.pending_restored_tags.add("safe")
        assert editor._stage_add_tag("questionable")
        assert editor.current_tags.to_list()==["questionable"]
        assert editor._tag_history[-1][0]=="replace_conflicts"
        assert contexts[-1]["replacements"]==(("safe",0,True),)
        assert "safe" not in editor.pending_restored_tags
        assert not editor.pending_ignored_tags
        assert record.annotation.sdxl_tags==["safe"]
        editor._refresh_tag_lists(); editor._refresh_suggestions()
        assert editor.confirmed_conflict_status.text()=="No confirmed conflicts."

        editor._undo_tag_change()
        assert editor.current_tags.to_list()==["safe"]
        assert "safe" in editor.pending_restored_tags
        assert ("tag","questionable") in editor._suggested
        assert not editor._tag_history
        assert not record.sidecar_path.exists()
    finally:
        editor._confirm_discard=lambda:True
        editor.close(); app.processEvents()


def test_image_editor_explains_and_resolves_reviewed_rating_conflict(
    monkeypatch,tmp_path,
):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from core import CharacterDatabase,ContentSensitivity,ImageRecord,TagDatabase
    import qt_app.image_data_editor as editor_module

    class EmptyConflictEngine:
        conflicts=SimpleNamespace(rules=())

        @staticmethod
        def conflicts_for_tags(_image,_values):
            return ()

        @staticmethod
        def conflict_warnings(_image,_before,_after):
            return []

        @staticmethod
        def is_evidence_rejected(_value):
            return False

    app=QApplication.instance() or QApplication([])
    monkeypatch.setattr(editor_module,"CATEGORIES_PATH",tmp_path/"categories.json")
    image=tmp_path/"rating-review.png"
    image.write_bytes(b"not a rendered preview")
    record=ImageRecord(image)
    record.annotation.sdxl_tags=["sensitive","breasts"]
    knowledge=TagDatabase(tmp_path/"tags.json")
    for rating in ("sensitive","questionable"):
        known=knowledge.add_known_tag(rating,category="rating")
        known.content_sensitivity=ContentSensitivity(
            rating,[],1.0,"reviewed",
        )
    evidence=knowledge.add_known_tag("breasts",category="appearance_body")
    evidence.content_sensitivity=ContentSensitivity(
        "questionable",["nudity"],1.0,"reviewed",
    )
    knowledge.save()
    characters=CharacterDatabase(tmp_path/"characters"); characters.load()
    editor=editor_module.ImageDataEditor(
        record,knowledge=knowledge,characters=characters,allow_ai=False,
        image_knowledge_only=True,
    )
    editor.automation_engine=EmptyConflictEngine()
    editor._refresh_tag_lists(); editor._refresh_suggestions()
    editor.resize(1180,760); editor.show(); app.processEvents()
    try:
        assert not editor.rating_review_panel.isHidden()
        assert editor.rating_review_panel.isVisibleTo(editor)
        assert not editor.confirmed_tags_group.isAncestorOf(
            editor.rating_review_panel
        )
        assert editor.rating_review_panel.geometry().bottom()<editor.tag_workspace_splitter.geometry().top()
        assert editor.rating_review_panel.height()<=150
        assert editor.tag_chips.scroll.height()>=100
        assert editor.use_required_rating_button.isVisibleTo(editor)
        assert editor.show_rating_tags_button.isVisibleTo(editor)
        assert editor.rating_review_summary.text()==(
            "Sensitive conflicts with the reviewed Questionable rating rule "
            "for breasts."
        )
        assert editor.use_required_rating_button.text()=="Use Questionable Rating"
        assert editor.show_rating_tags_button.text()=="Review 1 Tag"
        assert "breasts" in editor.show_rating_tags_button.toolTip()
        assert "No confirmed conflicts" not in editor.confirmed_conflict_status.text()
        assert editor.confirmed_tag_filter.itemText(2)==(
            "Conflicts / Ownership"
        )

        editor._show_rating_conflict_tags()
        assert editor.confirmed_tag_filter.currentData()=="conflicts"
        assert set(editor.tag_chips.selected_values())=={"breasts"}

        editor._stage_required_rating()
        assert editor.current_tags.normalized_set()=={"questionable","breasts"}
        assert editor._rating_conflict_detail is None, editor._rating_conflict_detail
        assert editor.rating_review_panel.isHidden()
        assert editor.confirmed_conflict_status.text()=="No confirmed conflicts."
        assert record.annotation.sdxl_tags==["sensitive","breasts"]
        assert editor.undo_tag_button.isEnabled()

        editor._undo_tag_change()
        assert editor.current_tags.normalized_set()=={"sensitive","breasts"}
        assert not editor.rating_review_panel.isHidden()
        assert not record.sidecar_path.exists()
    finally:
        editor._confirm_discard=lambda:True
        editor.close(); app.processEvents()


def test_image_editor_keeps_rating_review_compact_when_revealed_after_open(
    monkeypatch,tmp_path,
):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from core import CharacterDatabase,ContentSensitivity,ImageRecord,TagDatabase
    import qt_app.image_data_editor as editor_module

    app=QApplication.instance() or QApplication([])
    monkeypatch.setattr(editor_module,"CATEGORIES_PATH",tmp_path/"categories.json")
    image=tmp_path/"dynamic-rating-review.png"
    image.write_bytes(b"not a rendered preview")
    record=ImageRecord(image)
    record.annotation.sdxl_tags=["general","blue eyes"]
    knowledge=TagDatabase(tmp_path/"tags.json")
    general=knowledge.add_known_tag("general",category="rating")
    general.content_sensitivity=ContentSensitivity(
        "general",[],1.0,"reviewed",
    )
    eyes=knowledge.add_known_tag("blue eyes",category="appearance_eyes")
    eyes.content_sensitivity=ContentSensitivity(
        "general",[],1.0,"reviewed",
    )
    characters=CharacterDatabase(tmp_path/"characters"); characters.load()
    editor=editor_module.ImageDataEditor(
        record,knowledge=knowledge,characters=characters,allow_ai=False,
        image_knowledge_only=True,
    )
    editor.resize(1180,760); editor.show(); app.processEvents()
    try:
        assert editor.rating_review_panel.isHidden()
        eyes.content_sensitivity=ContentSensitivity(
            "questionable",["synthetic dynamic coverage"],1.0,"reviewed",
        )
        editor._refresh_tag_lists(); app.processEvents()
        assert not editor.rating_review_panel.isHidden()
        assert editor.rating_review_panel.height()<=150
        editor._show_rating_conflict_tags(); app.processEvents()
        assert set(editor.tag_chips.selected_values())=={"blue eyes"}
        assert editor.rating_review_panel.height()<=150
        assert editor.rating_review_panel.geometry().bottom()<(
            editor.tag_workspace_splitter.geometry().top()
        )
        assert editor.tag_workspace_splitter.height()>300
    finally:
        editor._confirm_discard=lambda:True
        editor.close(); app.processEvents()


def test_image_editor_header_reuses_space_without_hiding_image_context(
    monkeypatch,tmp_path,
):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from core import CharacterDatabase,ImageRecord,TagDatabase
    import qt_app.image_data_editor as editor_module

    app=QApplication.instance() or QApplication([])
    monkeypatch.setattr(editor_module,"CATEGORIES_PATH",tmp_path/"categories.json")
    image=tmp_path/(
        "a-deliberately-long-selected-image-name-that-must-remain-available.png"
    )
    image.write_bytes(b"not a rendered preview")
    record=ImageRecord(image)
    knowledge=TagDatabase(tmp_path/"tags.json")
    characters=CharacterDatabase(tmp_path/"characters"); characters.load()
    editor=editor_module.ImageDataEditor(
        record,knowledge=knowledge,characters=characters,
        settings=AppSettings(),allow_ai=True,image_knowledge_only=True,
    )
    editor.resize(1180,760); editor.show(); app.processEvents()
    try:
        assert editor.prepare_action_bar.parent() is editor.editor_header
        assert editor.prepare_action_bar.isVisibleTo(editor)
        assert editor.help_button.parent() is editor.editor_header
        assert editor.editor_header.height()<=60
        assert editor.body_splitter.geometry().top()<80
        compact_height=editor.tag_activity_tabs.height()
        assert compact_height<=220
        assert editor.confirmed_tags_scroll.height()>compact_height
        assert editor.preview_title.completeText()==image.name
        assert editor.preview_title.toolTip()==image.name
        assert editor.preview_title.accessibleName()==f"Selected image: {image.name}"
        assert not editor.preview_title.wordWrap()
        editor.tag_activity_tabs.setCurrentWidget(editor.available_tags_group)
        app.processEvents()
        assert editor.tag_activity_tabs.height()>compact_height
    finally:
        editor.close(); app.processEvents()


def test_image_editor_keeps_pending_selection_actions_outside_findings_scroll(
    monkeypatch,tmp_path,
):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtCore import QPoint
    from PySide6.QtWidgets import QApplication
    from core import CharacterDatabase,ImageRecord,TagDatabase
    import qt_app.image_data_editor as editor_module

    app=QApplication.instance() or QApplication([])
    monkeypatch.setattr(editor_module,"CATEGORIES_PATH",tmp_path/"categories.json")
    image=tmp_path/"many-pending-tags.png"
    image.write_bytes(b"not a rendered preview")
    tags=[f"pending tag {index}" for index in range(25)]
    record=ImageRecord(image)
    record.annotation.source["candidate_findings"]=[
        {"kind":"tag","value":value,"sources":["AI Tags"]}
        for value in tags
    ]
    knowledge=TagDatabase(tmp_path/"tags.json")
    for value in tags:
        knowledge.add_known_tag(value,category="general")
    characters=CharacterDatabase(tmp_path/"characters"); characters.load()
    editor=editor_module.ImageDataEditor(
        record,knowledge=knowledge,characters=characters,
        allow_ai=False,image_knowledge_only=True,
    )
    editor.resize(1180,760); editor.show(); app.processEvents()
    try:
        editor.tabs.setCurrentWidget(editor.image_data_tab)
        editor.tag_activity_tabs.setCurrentWidget(editor.pending_tags_page)
        editor.pending_tag_chips.select_values(tags[:16])
        app.processEvents()

        footer_rect=editor.pending_tag_footer.rect().translated(
            editor.pending_tag_footer.mapTo(
                editor.pending_tags_page,QPoint(0,0),
            )
        )
        assert editor.pending_tag_chips.height()<=220
        assert editor.pending_tag_footer.isVisibleTo(editor)
        assert editor.pending_tags_page.rect().contains(footer_rect)
        assert editor.confirm_tag_suggestions.isVisibleTo(editor)
        assert editor.ignore_tag_suggestions.isVisibleTo(editor)

        footer_geometry=editor.pending_tag_footer.geometry()
        scroll=editor.pending_tags_scroll.verticalScrollBar()
        scroll.setValue(scroll.maximum()); app.processEvents()
        assert editor.pending_tag_footer.geometry()==footer_geometry
        assert editor.confirm_tag_suggestions.isVisibleTo(editor)
    finally:
        editor.close(); app.processEvents()


def test_automation_engine_exposes_structured_prospective_conflicts(tmp_path):
    from core import (
        AutomationEngine,ConflictRule,ConflictRuleEngine,ImageRecord,
    )

    image=tmp_path/"conflict.png"
    image.write_bytes(b"synthetic")
    record=ImageRecord(image)
    record.annotation.sdxl_tags=["safe"]
    engine=AutomationEngine(
        {},conflicts=ConflictRuleEngine([
            ConflictRule(
                "rating",["safe","questionable"],label="Rating conflict",
            ),
        ]),
    )
    assert not engine.conflicts_for_tags(record,("safe",))
    matches=engine.conflicts_for_tags(record,("safe","questionable"))
    assert len(matches)==1
    assert matches[0].rule.id=="rating"
    assert matches[0].found_tags==["safe","questionable"]
    assert engine.introduced_conflicts(
        record,("safe",),("safe","questionable"),
    )==matches
    assert engine.conflict_warnings(
        record,("safe",),("safe","questionable"),
    )==[matches[0].message]


def test_tag_convenience_preferences_round_trip(tmp_path):
    from core import AppSettings

    path=tmp_path/"settings.json"
    AppSettings(favorite_sdxl_tags=["blue eyes","BLUE_EYES"],recent_sdxl_tags=["solo","1girl"]).save(path)
    restored=AppSettings.load(path)
    assert restored.favorite_sdxl_tags==["blue eyes"]
    assert restored.recent_sdxl_tags==["solo","1girl"]
