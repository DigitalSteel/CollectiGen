"""Visible Dashboard to Guided Setup save/return route on synthetic folders."""

import json
import os
import time
from pathlib import Path
from unittest.mock import Mock, patch

from PySide6.QtCore import Qt, QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication,QDialog,QMessageBox,QPushButton


def _wait(predicate, scope, seconds=20):
    deadline=time.monotonic()+seconds
    while time.monotonic()<deadline:
        scope.settle(2)
        if predicate():
            return
        time.sleep(.005)
    assert predicate()


def test_dashboard_guided_setup_library_recheck_save_return_and_finish(
    monkeypatch,tmp_path,qt_test_scope,
):
    from core import NvidiaGpuProfile,paths
    from core.library_profiles import LibraryProfile,LibraryProfileRegistry,LibraryRole
    from core.settings import AppSettings
    from core import settings as settings_module
    from qt_app import dataset_page,main_window
    from qt_app.main_window import TagManagerWindow
    from qt_app.onboarding_dialog import OnboardingDialog

    monkeypatch.setenv("TAG_MANAGER_UI_TEST","1")
    monkeypatch.setattr(paths,"USER_DATA_DIR",tmp_path)
    monkeypatch.setattr(dataset_page,"USER_DATA_DIR",tmp_path)
    settings_path=tmp_path/"settings.json"
    monkeypatch.setattr(settings_module,"DEFAULT_SETTINGS_PATH",settings_path)
    monkeypatch.setattr(main_window,"SETTINGS_PATH",settings_path)
    library=tmp_path/"returning-library"
    profile=LibraryProfile.create("Returning library",library,LibraryRole.LOCAL_ONLY)
    settings=AppSettings()
    settings.set_library_registry(LibraryProfileRegistry((profile,)),active_library_id=profile.stable_id)
    settings.problems_directory=str(tmp_path/"problems")
    settings.recycle_directory=str(tmp_path/"recycle")
    settings.ai_models_directory=str(tmp_path/"models")
    settings.check_dependencies_on_startup=False
    settings.check_updates_on_startup=False
    settings.restore_last_dataset=False
    settings.save(settings_path)

    output_dir=os.environ.get("COLLECTIGEN_GUIDED_SETUP_CAPTURE_DIR")
    theme=os.environ.get("COLLECTIGEN_GUIDED_SETUP_THEME","dark")
    assert theme in {"dark","light"}
    captures=[]
    if output_dir:
        import qt_visual_test as visual
        from PySide6.QtGui import QFont,QFontDatabase
        from qt_app.theme import apply_theme
        from tools.test_evidence import build_test_evidence,claim_output_directory
        from version import VERSION

        font_root=Path(os.environ.get("WINDIR","C:/Windows"))/"Fonts"
        for name in ("segoeui.ttf","segoeuib.ttf"):
            assert QFontDatabase.addApplicationFont(str(font_root/name))>=0
        qt_test_scope.app.setFont(QFont("Segoe UI",10))
        apply_theme(qt_test_scope.app,theme,False)
        output=claim_output_directory(Path(output_dir))
        visual.OUTPUT=output

    def capture(widget,name,width=1920,height=1080):
        if output_dir:
            captures.append(visual.capture(qt_test_scope.app,widget,name,width,height))

    service=Mock(); service.components.return_value=[]
    service.capability_ready.return_value=False
    with (
        patch("qt_app.onboarding_dialog.DependencyService",return_value=service) as dependency_class,
        patch("qt_app.pages.nvidia_gpu_profile",return_value=NvidiaGpuProfile(0,"Fixture RTX",16*1024)),
        patch("qt_app.pages.SetupPage._nf4_component_ready",return_value=True),
    ):
        dependency_class.format_size.return_value="120 GiB"
        window=qt_test_scope.show(
            TagManagerWindow(settings=settings,genuinely_new_profile=False),size=(1920,1080),
        )
        _wait(lambda: window.dashboard.setup_notice_button.isVisible(),qt_test_scope)
        capture(window,"01_dashboard_review_setup")

        phase=["first"]
        errors=[]

        def operate_dialog():
            dialog=window._onboarding_dialog
            if not isinstance(dialog,OnboardingDialog) or not dialog.isVisible():
                return
            try:
                if phase[0]=="first":
                    assert dialog.pages.currentIndex()==1
                    assert dialog.location_tasks.currentIndex()==0
                    assert "not created yet" in dialog.library_availability.text()
                    capture(dialog,"02_library_needs_folder",980,720)
                    library.mkdir()
                    QTest.mouseClick(dialog.check_library_button,Qt.LeftButton)
                    assert "Available now" in dialog.library_availability.text()
                    QTest.mouseClick(dialog.location_tasks.tabBar(),Qt.LeftButton,
                        pos=dialog.location_tasks.tabBar().tabRect(1).center())
                    incoming=dialog.location_fields["ingest_directory"]
                    assert incoming.isVisible()
                    QTest.mouseClick(incoming,Qt.LeftButton)
                    QTest.keyClicks(incoming,str(library))
                    with patch("qt_app.onboarding_dialog.QMessageBox.warning") as warning:
                        QTest.mouseClick(dialog.next_button,Qt.LeftButton)
                    warning.assert_called_once()
                    QApplication.processEvents()
                    assert dialog.pages.currentIndex()==1
                    assert dialog.location_tasks.currentIndex()==1 and incoming.hasFocus()
                    assert "location issue needs correction" in dialog.location_summary.text()
                    capture(dialog,"03_overlap_routes_to_incoming",980,720)
                    QTest.keyClick(incoming,Qt.Key_A,Qt.ControlModifier)
                    QTest.keyClicks(incoming,str(tmp_path/"incoming"))
                    assert "Folder choices changed" in dialog.location_summary.text()
                    QTest.mouseClick(dialog.location_checks_button,Qt.LeftButton)
                    assert "Locations can be saved" in dialog.location_summary.text()
                    capture(dialog,"04_incoming_corrected",980,720)
                    QTest.mouseClick(dialog.location_tasks.tabBar(),Qt.LeftButton,
                        pos=dialog.location_tasks.tabBar().tabRect(2).center())
                    assert dialog.location_fields["ai_models_directory"].isVisible()
                    assert dialog.location_fields["ai_models_directory"].text()==str(tmp_path/"models")
                    capture(dialog,"05_ai_model_folder",980,720)
                    QTest.mouseClick(dialog.location_tasks.tabBar(),Qt.LeftButton,
                        pos=dialog.location_tasks.tabBar().tabRect(0).center())
                    assert dialog.location_fields["ingest_directory"].text()==str(tmp_path/"incoming")
                    phase[0]="paused"
                    QTest.mouseClick(dialog.pause_button,Qt.LeftButton)
                elif phase[0]=="reopened":
                    assert dialog.pages.currentIndex()==1
                    assert dialog.library_registry.get(profile.stable_id).root==str(library)
                    assert "Available now" in dialog.library_availability.text()
                    QTest.mouseClick(dialog.location_tasks.tabBar(),Qt.LeftButton,
                        pos=dialog.location_tasks.tabBar().tabRect(1).center())
                    assert dialog.location_fields["ingest_directory"].text()==str(tmp_path/"incoming")
                    capture(dialog,"06_saved_return",980,720)
                    phase[0]="finishing"
                elif phase[0]=="finishing":
                    if dialog.pages.currentIndex()==4:
                        assert "Returning library" in dialog.review_text.toPlainText()
                        capture(dialog,"07_review_before_finish",980,720)
                        phase[0]="finished"
                    QTest.mouseClick(dialog.next_button,Qt.LeftButton)
            except Exception as exc:
                errors.append(f"{phase[0]}: {type(exc).__name__}: {exc}")
                timer.stop()
                dialog.done(QDialog.Rejected)

        timer=qt_test_scope.own_timer(QTimer())
        timer.setInterval(20)
        timer.timeout.connect(operate_dialog)
        timer.start()
        QTest.mouseClick(window.dashboard.setup_notice_button,Qt.LeftButton)
        assert not errors,errors
        assert phase[0]=="paused"
        saved=AppSettings.load(settings_path)
        assert saved.onboarding_step=="locations"
        assert saved.library_registry().get(profile.stable_id).root==str(library)
        assert saved.ingest_directory==str(tmp_path/"incoming")

        setup_item=next(window.navigation.item(index) for index in range(window.navigation.count())
                        if window.navigation.item(index).text()=="Setup")
        window.navigation.scrollToItem(setup_item)
        QTest.mouseClick(window.navigation.viewport(),Qt.LeftButton,
                         pos=window.navigation.visualItemRect(setup_item).center())
        _wait(lambda: window.setup_page is not None and window.setup_page.guided_setup_button.isVisible(),
              qt_test_scope)
        phase[0]="reopened"
        QTest.mouseClick(window.setup_page.guided_setup_button,Qt.LeftButton)
        timer.stop()
        assert not errors,errors
        assert phase[0]=="finished"
        saved=AppSettings.load(settings_path)
        assert saved.onboarding_status=="completed"
        assert saved.active_library_id==profile.stable_id
        assert saved.library_registry().get(profile.stable_id).root==str(library)
        assert saved.ingest_directory==str(tmp_path/"incoming")
        assert not (tmp_path/"incoming").exists()
        _wait(lambda: window.setup_page._component_inventory_task is None,qt_test_scope)
        assert not window.setup_page.has_unsaved_changes()
        assert window.setup_page.joy_quantization.currentData()=="bf16"
        QTest.mouseClick(window.setup_page.workflow_default_buttons["analysis"],Qt.LeftButton)
        assert window.setup_page.settings_navigation.current_section=="ai_models_runtime"
        assert window.setup_page.joy_quantization.currentData()=="nf4"
        assert "ai" in window.setup_page._dirty_sections
        capture(window,"06_ai_recommendation_on_intent")
        # The AI recommendation is now a separate, deliberate Setup choice.
        close_choices=[]
        def finish_close():
            prompt=next((widget for widget in QApplication.topLevelWidgets()
                         if isinstance(widget,QMessageBox) and widget.isVisible()),None)
            if prompt is None:
                return
            discard=prompt.findChild(QPushButton,"discardPendingSetupChanges")
            if discard is not None:
                capture(prompt,"07_ai_pending_choice",900,600)
                close_choices.append("discard")
                QTest.mouseClick(discard,Qt.LeftButton)
        close_timer=qt_test_scope.own_timer(QTimer())
        close_timer.setInterval(20)
        close_timer.timeout.connect(finish_close)
        close_timer.start()
        window.close()
        close_timer.stop()
        assert not window.isVisible()
        assert close_choices==["discard"]
        saved=AppSettings.load(settings_path)
        assert saved.joycaption_quantization=="bf16"
        assert not saved.joycaption_quantization_explicit

    if output_dir:
        assert not {item["name"]:item["issues"] for item in captures if item["issues"]}
        evidence=build_test_evidence(Path(__file__).resolve().parents[1],VERSION,Path(__file__))
        (output/"report.json").write_text(json.dumps({
            **evidence,"scope":"synthetic Dashboard to saved Guided Setup return",
            "theme":theme,
            "captures":captures,
        },indent=2),encoding="utf-8")
