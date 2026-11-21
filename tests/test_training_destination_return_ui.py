"""Synthetic Training entry retains unsaved choices across destination Cancel."""
import json
import os
import time
from pathlib import Path

from PySide6.QtCore import QPoint, QRect, Qt, QTimer
from PySide6.QtTest import QTest

from tests.test_training_collection_return_ui import _navigate, _wait


def _exercise_training_review(monkeypatch, tmp_path, qt_test_scope, *,correct_caption=False):
    from PIL import Image
    from PySide6.QtWidgets import QApplication, QAbstractButton, QDialog, QDialogButtonBox
    from core import (ImageRecord, LibraryImageIdentity, TagDatabase,
                      TrainingCandidateSelectionService, TrainingGoal,
                      TrainingPermissionDisposition, TrainingPlanDraftStore, paths)
    from core.library_profiles import LibraryProfile, LibraryProfileRegistry, LibraryRole
    from core.settings import AppSettings
    from core import settings as settings_module
    from core.app_state import AppState
    from qt_app import dataset_page
    from qt_app.main_window import TagManagerWindow
    from qt_app.image_data_editor import ImageDataEditor
    from qt_app.training_candidate_plan_dialog import TrainingConfigurationDialog, TrainingCandidateOverrideDialog
    from qt_app.training_package_dialog import (TrainingPackageDestinationDialog,
                                               TrainingPackagePlanDialog, TrainingPackageResultDialog)

    monkeypatch.setenv("TAG_MANAGER_UI_TEST", "1")
    for module in (paths, dataset_page):
        monkeypatch.setattr(module, "USER_DATA_DIR", tmp_path)
        monkeypatch.setattr(module, "TRAINING_PLAN_DRAFTS_PATH", tmp_path / "drafts.json")
    monkeypatch.setattr(settings_module, "DEFAULT_SETTINGS_PATH", tmp_path / "settings.json")
    library = tmp_path / "synthetic-library"
    library.mkdir()
    image = library / "hero.png"
    Image.new("RGB", (1024, 1024), "black").save(image)
    record = ImageRecord(image)
    record.annotation.sdxl_tags = ["hero", "portrait"]
    record.modified = True
    record.save_sidecar(force=True)
    untouched=[]
    if correct_caption:
        image.with_suffix(".txt").write_text("hero, portrait",encoding="utf-8")
        unrelated=library/"unselected.png"
        Image.new("RGB",(1024,1024),"green").save(unrelated)
        other=ImageRecord(unrelated)
        other.annotation.sdxl_tags=["portrait"]
        other.modified=True; other.save_sidecar(force=True)
        untouched=[image.with_suffix(".txt"),unrelated,other.sidecar_path]
    profile = LibraryProfile.create("Synthetic Training Images", library, LibraryRole.LOCAL_ONLY)
    settings = AppSettings()
    settings.set_library_registry(LibraryProfileRegistry([profile]), active_library_id=profile.stable_id)
    settings.library_scope_ids = [profile.stable_id]
    settings.restore_last_dataset = True
    settings.check_dependencies_on_startup = settings.check_updates_on_startup = False
    settings.suggest_wd_for_missing_tags = settings.suggest_joycaption_for_missing_descriptions = False
    settings.save()
    tags=TagDatabase(tmp_path/"tags.json")
    for name in ("hero","portrait"):
        tags.add_known_tag(name,category="uncategorized")
    tags.save()
    service = TrainingCandidateSelectionService(tags)
    plan = service.plan((image,), TrainingGoal("Teach hero", kind="character", base_model_id="sha256:" + "a" * 64),
                        identities={image: LibraryImageIdentity(profile.stable_id, image.name)})
    plan = service.apply_permission_disposition(plan, TrainingPermissionDisposition("proceed", "Reviewed synthetic scope.", True))
    TrainingPlanDraftStore(tmp_path / "drafts.json").save_plan(plan, "Hero draft")
    before = {path: path.read_bytes() for path in (image, record.sidecar_path, tmp_path / "drafts.json")}
    exports = tmp_path / "exports"
    exports.mkdir()
    destination = exports / "hero-package"
    reports = []
    capture_dir = os.environ.get("COLLECTIGEN_TRAINING_DESTINATION_CAPTURE_DIR")
    if capture_dir:
        import qt_visual_test as visual
        from PySide6.QtGui import QFont, QFontDatabase
        from qt_app.theme import apply_theme
        from tools.test_evidence import claim_output_directory
        for filename in ("segoeui.ttf", "segoeuib.ttf"):
            assert QFontDatabase.addApplicationFont(str(Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts" / filename)) >= 0
        qt_test_scope.app.setFont(QFont("Segoe UI", 10))
        output = claim_output_directory(Path(capture_dir))
        monkeypatch.setattr(visual, "OUTPUT", output)
        apply_theme(qt_test_scope.app, os.environ.get("COLLECTIGEN_TRAINING_DESTINATION_THEME", "dark"), False)

    def capture(widget, name, width=1920, height=1080):
        if capture_dir:
            running = driver is not None and driver.isActive()
            if running: driver.stop()
            try: reports.append(visual.capture(qt_test_scope.app, widget, name, width, height))
            finally:
                if running: driver.start()

    driver = None
    state=AppState(settings=settings,knowledge=tags)
    window = qt_test_scope.show(TagManagerWindow(settings=settings,state=state,genuinely_new_profile=False), size=(1920, 1080))
    _navigate(window, "Dataset")
    refresh = next(button for button in window.findChildren(QAbstractButton)
                   if button.isVisible() and button.text().replace("&", "") == "Refresh Libraries")
    QTest.mouseClick(refresh, Qt.LeftButton)
    _wait(lambda: window.dataset_page.dataset is not None
          and image in window.dataset_page.dataset.images and window._scan_thread is None,
          qt_test_scope, seconds=30)
    _navigate(window, "Training")
    _wait(lambda: window.training_page._loaded and window.training_page._task is None, qt_test_scope)
    training = window.training_page
    training.kind.setFocus(); QTest.keyClick(training.kind, Qt.Key_Down)
    _wait(lambda: training._task is None and training.items.topLevelItemCount() == 1, qt_test_scope)
    row = training.items.topLevelItem(0)
    QTest.mouseClick(training.items.viewport(), Qt.LeftButton, pos=training.items.visualItemRect(row).center())
    # Gallery reconciliation shares Dataset admission with the fresh draft read.
    _wait(lambda: "dataset" not in window.state._operation_gate, qt_test_scope, seconds=30)
    QTest.mouseClick(training.open_button, Qt.LeftButton)
    _wait(lambda: training._review is not None, qt_test_scope, seconds=30)
    review = training._review
    def assert_fixed_review():
        for widget in (review.summary, review.tabs.tabBar(), review.package_button,
                       review.close_button, review.save_draft_button):
            assert widget.isVisibleTo(window)
            assert window.rect().contains(QRect(widget.mapTo(window,QPoint()),widget.size()))
        assert training._review_container.layout().indexOf(review)==0

    assert_fixed_review()
    capture(window, "01_training_review")
    errors = []
    mode = ["configure"]
    caption = "The synthetic hero wears a blue coat and stands beside a tall tree."
    results = []
    expected = [None]

    def drive():
        try:
            visible = [widget for widget in QApplication.topLevelWidgets() if widget.isVisible()]
            config = next((widget for widget in visible if isinstance(widget, TrainingConfigurationDialog)), None)
            override = next((widget for widget in visible if isinstance(widget, TrainingCandidateOverrideDialog)), None)
            chooser = next((widget for widget in visible if isinstance(widget, TrainingPackageDestinationDialog)), None)
            package = next((widget for widget in visible if isinstance(widget, TrainingPackagePlanDialog)), None)
            result = next((widget for widget in visible if isinstance(widget, TrainingPackageResultDialog)), None)
            editor = next((widget for widget in visible if isinstance(widget, ImageDataEditor)), None)
            if editor is not None and mode[0] in {"editor-cancel","editor-save"}:
                action=mode[0]; mode[0]="editor-returning"
                assert editor.tabs.currentIndex()==1
                if action=="editor-cancel":
                    capture(editor,"02d_cancel_description_editor")
                    cancel=next(button for button in editor.findChildren(QAbstractButton)
                                if button.isVisible() and button.text()=="Cancel")
                    QTest.mouseClick(cancel,Qt.LeftButton)
                else:
                    QTest.mouseClick(editor.prose.viewport(),Qt.LeftButton)
                    QTest.keyClicks(editor.prose,caption)
                    capture(editor,"02g_save_description_editor")
                    QTest.mouseClick(editor.save_button,Qt.LeftButton)
                    assert editor.persisted_changes,editor.save_status.text()
            elif config is not None:
                QTest.mouseClick(config.tabs.tabBar(), Qt.LeftButton, pos=config.tabs.tabBar().tabRect(1).center())
                config.epochs.setFocus(); QTest.keyClick(config.epochs, Qt.Key_Up)
                QTest.mouseClick(config.override_reason.viewport(), Qt.LeftButton)
                QTest.keyClicks(config.override_reason, "One extra epoch for this pending study.")
                mode[0] = "configured"
                QTest.mouseClick(config.save_button, Qt.LeftButton)
            elif override is not None:
                QTest.mouseClick(override.reason.viewport(), Qt.LeftButton)
                QTest.keyClicks(override.reason, "Keep this reviewed portrait in training.")
                QTest.mouseClick(override.save_button, Qt.LeftButton)
            elif chooser is not None:
                if mode[0] == "cancel":
                    capture(chooser, "03_destination_before_cancel", 840, 640)
                    QTest.mouseClick(chooser.findChild(QDialogButtonBox).button(QDialogButtonBox.Cancel), Qt.LeftButton)
                else:
                    chooser.parent_folder.setFocus(); QTest.keyClick(chooser.parent_folder, Qt.Key_A, Qt.ControlModifier)
                    QTest.keyClicks(chooser.parent_folder, str(exports))
                    chooser.package_name.setFocus(); QTest.keyClick(chooser.package_name, Qt.Key_A, Qt.ControlModifier)
                    QTest.keyClicks(chooser.package_name, destination.name)
                    QTest.mouseClick(chooser.preview_button, Qt.LeftButton)
            elif package is not None:
                assert package.plan.candidate_manifest == expected[0]
                capture(package, "05_exact_package_review")
                if package.privacy_confirmation is not None:
                    QTest.mouseClick(package.privacy_confirmation, Qt.LeftButton)
                assert package.build_button.isEnabled()
                QTest.mouseClick(package.build_button, Qt.LeftButton)
            elif result is not None:
                results.append(result.result)
                capture(result, "06_package_complete")
                driver.stop()
                QTest.mouseClick(result.findChild(QDialogButtonBox).button(QDialogButtonBox.Close), Qt.LeftButton)
        except Exception as exc:
            errors.append(f"{mode[0]}: {type(exc).__name__}: {exc}")
            driver.stop()
            for widget in QApplication.topLevelWidgets():
                if isinstance(widget, QDialog) and widget.isVisible(): widget.done(QDialog.Rejected)

    driver = qt_test_scope.own_timer(QTimer())
    driver.setInterval(25); driver.timeout.connect(drive); driver.start()
    watchdog=qt_test_scope.own_timer(QTimer())
    watchdog.setSingleShot(True)
    def timed_out():
        errors.append(f"Timed out in synthetic modal stage {mode[0]}")
        driver.stop()
        for widget in QApplication.topLevelWidgets():
            if isinstance(widget,QDialog) and widget.isVisible():
                widget.done(QDialog.Rejected)
    watchdog.timeout.connect(timed_out); watchdog.start(180000)
    tabs = review.tabs.tabBar()
    QTest.mouseClick(tabs, Qt.LeftButton, pos=tabs.tabRect(3).center())
    qt_test_scope.settle()
    bar=review.training_setup_scroll.verticalScrollBar()
    if capture_dir and not correct_caption:
        # Overflow is a supported-font visual assertion, not a platform-default
        # font prerequisite for the connected destination/correction behavior.
        assert bar.maximum()>0
    bar.setFocus(); QTest.keyClick(bar,Qt.Key_End)
    qt_test_scope.settle()
    assert bar.value()==bar.maximum()
    assert_fixed_review()
    assert review.configure_button.isVisibleTo(window)
    assert window.rect().contains(QRect(review.configure_button.mapTo(window,QPoint()),review.configure_button.size()))
    scroll_position=bar.value()
    selected=review.tree.currentItem().data(0,Qt.UserRole)
    capture(window,"02_setup_details_end")
    QTest.mouseClick(tabs,Qt.LeftButton,pos=tabs.tabRect(0).center())
    assert review.tree.currentItem().data(0,Qt.UserRole)==selected
    QTest.mouseClick(tabs,Qt.LeftButton,pos=tabs.tabRect(3).center())
    assert bar.value()==scroll_position
    assert_fixed_review()
    QTest.mouseClick(review.details_button,Qt.LeftButton)
    QTest.mouseClick(tabs,Qt.LeftButton,pos=tabs.tabRect(4).center())
    qt_test_scope.settle()
    assert review.workflow_context.isVisibleTo(window)
    assert "sha256:" in review.workflow_context.labels["model"].text()
    assert review.draft_detail.isVisibleTo(window) and "saved snapshot" in review.draft_detail.text()
    assert_fixed_review()
    capture(window,"02b_exact_provenance")
    QTest.mouseClick(tabs,Qt.LeftButton,pos=tabs.tabRect(3).center())
    assert bar.value()==scroll_position
    QTest.mouseClick(review.configure_button, Qt.LeftButton)
    assert not errors, errors
    assert review.plan.configuration.epochs == plan.configuration.epochs + 1
    QTest.mouseClick(tabs, Qt.LeftButton, pos=tabs.tabRect(0).center())
    QTest.mouseClick(review.tree.viewport(), Qt.LeftButton, pos=review.tree.visualItemRect(review.tree.topLevelItem(0)).center())
    QTest.mouseClick(review.edit_override_button, Qt.LeftButton)
    assert not errors, errors
    expected[0] = review.plan.to_manifest_dict()
    if correct_caption:
        frozen=review.plan.frozen_scope
        configured=review.plan.configuration
        override=review.plan.candidates[0].user_override
        pending_draft=(tmp_path/"drafts.json").read_bytes()
        untouched_bytes={path:path.read_bytes() for path in untouched}
        def choose_description_finding():
            top=review.tree.topLevelItem(0)
            def descendants(item):
                yield item
                for index in range(item.childCount()):
                    yield from descendants(item.child(index))
            finding=next(item for item in descendants(top)
                         if "No useful plain-language sentence" in item.text(0))
            review.tree.expandItem(top)
            parent=finding.parent()
            while parent is not None:
                review.tree.expandItem(parent); parent=parent.parent()
            review.tree.scrollToItem(finding); qt_test_scope.settle()
            QTest.mouseClick(review.tree.viewport(),Qt.LeftButton,
                             pos=review.tree.visualItemRect(finding).center())
            assert review.fix_candidate_button.text()=="Edit Descriptions…"
            assert "No useful plain-language sentence" in review.selected_finding_summary.toPlainText()
            assert review.selected_finding_summary.isVisible()
        choose_description_finding()
        capture(window,"02c_missing_description_finding")
        original_sidecar=record.sidecar_path.read_bytes()
        mode[0]="editor-cancel"
        QTest.mouseClick(review.fix_candidate_button,Qt.LeftButton)
        _wait(lambda: mode[0]=="editor-returning" and not review._review_busy
              and not review._refresh_required,qt_test_scope,seconds=30)
        assert not errors,errors
        assert ImageRecord(image).annotation.plain_language==[]
        assert record.sidecar_path.read_bytes()==original_sidecar
        choose_description_finding()
        mode[0]="editor-save"
        with monkeypatch.context() as failed_refresh:
            failed_refresh.setattr(TrainingCandidateSelectionService,"refresh_candidates",
                                  lambda *_a,**_k:(_ for _ in ()).throw(OSError("Synthetic evidence refresh refusal")))
            QTest.mouseClick(review.fix_candidate_button,Qt.LeftButton)
            _wait(lambda: mode[0]=="editor-returning" and not review._review_busy
                  and review._refresh_required,qt_test_scope,seconds=30)
        assert not errors,errors
        assert ImageRecord(image).annotation.plain_language==[caption]
        assert "Synthetic evidence refresh refusal" in review.refresh_status.text()
        assert not review.package_button.isEnabled() and not review.save_draft_button.isEnabled()
        capture(window,"02e_refresh_refused_same_plan")
        retry_started=time.monotonic()
        # The saved correction also refreshes the gallery through its existing
        # owner. An admission refusal is not an unfinished candidate refresh.
        _wait(lambda:"dataset" not in window.state._operation_gate,qt_test_scope,seconds=30)
        QTest.mouseClick(review.refresh_candidate_button,Qt.LeftButton)
        try:
            _wait(lambda: not review._review_busy,qt_test_scope,seconds=30)
            assert not review._refresh_required,review.refresh_status.text()
        except AssertionError:
            diagnostic=("Candidate refresh did not complete",review._review_busy,review._refresh_required,
                        review.refresh_status.text(),window.dataset_page._training_candidate_task is not None,
                        sorted(window.state._operation_gate))
            print(diagnostic,flush=True)
            raise AssertionError(diagnostic) from None
        print(f"Synthetic correction retry completed in {time.monotonic()-retry_started:.2f}s",flush=True)
        assert training._review is review and review.isVisible()
        assert review._selected_candidate().image==image
        assert review.plan.frozen_scope==frozen and review.plan.configuration==configured
        assert review.plan.candidates[0].user_override==override
        assert not any(issue.code=="profile_missing_description" for issue in review.plan.candidates[0].issues)
        assert caption in review.plan.candidates[0].caption
        assert not review.selected_finding_summary.isVisible()
        assert not review.selected_finding_summary.toPlainText()
        assert (tmp_path/"drafts.json").read_bytes()==pending_draft
        assert image.read_bytes()==before[image]
        assert all(path.read_bytes()==data for path,data in untouched_bytes.items())
        expected[0]=review.plan.to_manifest_dict()
        capture(window,"02f_corrected_same_plan")
    # Dataset loading may persist its normal sidecar reconciliation. Freeze
    # cancellation's baseline only after that existing preparation has settled.
    assert image.read_bytes() == before[image]
    assert (tmp_path / "drafts.json").read_bytes() == before[tmp_path / "drafts.json"]
    before = {path: path.read_bytes() for path in before}
    capture(window, "02_pending_customization")
    mode[0] = "cancel"
    QTest.mouseClick(review.package_button, Qt.LeftButton)
    assert not errors, errors
    assert training._review is review and review.isVisible()
    assert_fixed_review()
    qt_test_scope.settle()
    assert training.status.isVisible() and "Destination selection cancelled" in training.status.text()
    assert review.plan.to_manifest_dict() == expected[0]
    assert window.dataset_page._training_package_task is None and not destination.exists()
    assert all(path.read_bytes() == data for path, data in before.items())
    capture(window, "04_returned_same_review")
    with monkeypatch.context() as refused:
        refused.setattr(dataset_page, "TrainingPackageService", lambda *_a: (_ for _ in ()).throw(RuntimeError("Synthetic preparation refusal")))
        mode[0] = "refused"
        QTest.mouseClick(review.package_button, Qt.LeftButton)
    assert training._review is review and review.plan.to_manifest_dict() == expected[0]
    assert "Synthetic preparation refusal" in review.refresh_status.text()
    assert window.dataset_page._training_package_task is None and not destination.exists()
    assert "dataset" not in window.state._operation_gate
    with monkeypatch.context() as refused:
        refused.setattr(dataset_page, "start_qt_delivery_task", lambda *_a: (_ for _ in ()).throw(RuntimeError("Synthetic queue refusal")))
        mode[0] = "refused"
        QTest.mouseClick(review.package_button, Qt.LeftButton)
    assert training._review is review and review.plan.to_manifest_dict() == expected[0]
    assert window.dataset_page._training_package_task is None
    assert "dataset" not in window.state._operation_gate
    assert "Synthetic queue refusal" in review.refresh_status.text()
    assert training.status.isVisible() and "Synthetic queue refusal" in training.status.text()
    assert not destination.exists() and all(path.read_bytes() == data for path, data in before.items())
    capture(window, "04b_start_refused_same_review")
    mode[0] = "build"
    QTest.mouseClick(review.package_button, Qt.LeftButton)
    _wait(lambda: bool(results) or bool(errors), qt_test_scope, seconds=30)
    assert not errors, errors
    assert results[0].status == "created" and destination.is_dir()
    assert results[0].verification.manifest["candidate_plan"] == expected[0]
    if correct_caption:
        captions=list(destination.rglob("*.txt"))
        assert captions and any(caption in path.read_text(encoding="utf-8") for path in captions)
        assert all(path.read_bytes()==data for path,data in untouched_bytes.items())
    assert all(path.read_bytes() == data for path, data in before.items())
    if capture_dir:
        from tools.test_evidence import build_test_evidence
        from version import VERSION
        assert all(not report["issues"] for report in reports)
        report = build_test_evidence(Path(__file__).resolve().parents[1], VERSION, Path(__file__))
        report.update(scope="training-candidate-correction" if correct_caption else "training-destination-return", captures=reports)
        (output / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")


def _review_route(monkeypatch,tmp_path,qt_test_scope,*,correct_caption=False):
    try:
        _exercise_training_review(monkeypatch,tmp_path,qt_test_scope,correct_caption=correct_caption)
    except BaseException:
        # Failed synthetic assertions still deliberately discard the unfinished
        # review during scope cleanup; do not bypass the Qt ownership barrier.
        from qt_app.training_candidate_plan_dialog import QMessageBox
        monkeypatch.setattr(QMessageBox,"question",lambda *_a,**_k:QMessageBox.Yes)
        monkeypatch.setattr("qt_app.training_candidate_plan_dialog.question_with_learning",lambda *_a,**_k:QMessageBox.Yes)
        raise


def test_training_destination_cancel_retains_exact_unsaved_review(monkeypatch,tmp_path,qt_test_scope):
    _review_route(monkeypatch,tmp_path,qt_test_scope)


def test_training_candidate_description_correction_reaches_exact_package(monkeypatch,tmp_path,qt_test_scope):
    _review_route(monkeypatch,tmp_path,qt_test_scope,correct_caption=True)
