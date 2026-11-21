"""Synthetic Manager result through Organizer's visible Add Images controls."""
import json
import os
from pathlib import Path
from time import monotonic

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QFont, QFontDatabase
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QAbstractButton, QDialog, QFileDialog, QMenu

from core.app_state import AppState
from core.edit_service import MoveHistoryService
from core.generation_execution import GenerationExecutionService
from core.image_record import ImageRecord
from core.library_profiles import LibraryProfile, LibraryProfileRegistry, LibraryRole
from core.settings import AppSettings
from core.tag_database import TagDatabase
from qt_app.ingest_import_dialog import IngestImportPreviewDialog
from qt_app.main_window import TagManagerWindow
from suite_core.media_organizer.entry import make_window_type
from test_generation_execution import FakeAdapter, ImmediateJobs, prepared


def test_organizer_copies_verified_manager_result_through_visible_ingest(monkeypatch, tmp_path, qt_test_scope):
    monkeypatch.setenv("TAG_MANAGER_UI_TEST", "1")
    incoming = tmp_path / "Incoming Images"
    incoming.mkdir()
    copied_path_file = os.environ.get("COLLECTIGEN_SYNTHETIC_MANAGER_RECEIPT_PATH_FILE")
    if copied_path_file:
        selected_receipt = Path(Path(copied_path_file).read_text(encoding="utf-8"))
        receipt = json.loads(selected_receipt.read_bytes())
    else:
        service = GenerationExecutionService(tmp_path / "Manager" / "generation", ImmediateJobs())
        receipt = service.submit(FakeAdapter(), prepared(), confirmed=True).result
        selected_receipt = Path(receipt["outputs"][0]["path"]).with_name("receipt.json")
    output = Path(receipt["outputs"][0]["path"])
    sidecar = output.with_suffix(".tags.json")
    original = {p: p.read_bytes() for p in (output, sidecar, output.with_name("receipt.json"))}
    selections = []

    def choose(_parent, title, _folder, _filters):
        selections.append(title)
        return str(selected_receipt), ""

    monkeypatch.setattr(QFileDialog, "getOpenFileName", choose)
    settings = AppSettings()
    library_root = tmp_path.parent.parent if copied_path_file else tmp_path
    assert selected_receipt.is_relative_to(library_root)
    profile = LibraryProfile.create("Synthetic Library", library_root, LibraryRole.CLOUD_SYNCED)
    settings.set_library_registry(LibraryProfileRegistry([profile]), active_library_id=profile.stable_id)
    settings.library_scope_ids = [profile.stable_id]
    settings.ingest_directory = str(incoming)
    settings.restore_last_dataset = False
    settings.check_dependencies_on_startup = False
    settings.check_updates_on_startup = False
    state = AppState(settings=settings, knowledge=TagDatabase(tmp_path / "tags.json"),
                     moves=MoveHistoryService(tmp_path / "history.json", recover=False))
    app = qt_test_scope.app
    font = QFontDatabase.addApplicationFont("C:/Windows/Fonts/segoeui.ttf")
    assert font >= 0
    app.setFont(QFont(QFontDatabase.applicationFontFamilies(font)[0], 10))
    def dismiss_unexpected_modal():
        modal = app.activeModalWidget()
        if isinstance(modal, QDialog) and not isinstance(modal, IngestImportPreviewDialog):
            print("Unexpected modal:", modal.windowTitle(), flush=True)
            modal.reject()

    watchdog = qt_test_scope.own_timer(QTimer())
    watchdog.timeout.connect(dismiss_unexpected_modal)
    watchdog.start(2500)
    organizer = make_window_type(TagManagerWindow, current_application=lambda: app)
    window = qt_test_scope.show(organizer(settings=settings, state=state, genuinely_new_profile=False),
                                size=(1920, 1080))

    def wait(predicate):
        deadline = monotonic() + 15
        while monotonic() < deadline:
            result = predicate()
            if result:
                return result
            QTest.qWait(30)
        assert predicate(), window.statusBar().currentMessage()

    def click(widget):
        assert widget.isVisible() and widget.isEnabled()
        QTest.mouseClick(widget, Qt.LeftButton)

    click_target = next(window.navigation.item(row) for row in range(window.navigation.count())
                        if "Ingest" in window.navigation.item(row).text())
    QTest.mouseClick(window.navigation.viewport(), Qt.LeftButton,
                     pos=window.navigation.visualItemRect(click_target).center())
    page = wait(lambda: getattr(window, "ingest_page", None))
    add = wait(lambda: next((button for button in window.findChildren(QAbstractButton)
                            if button.isVisible() and button.isEnabled()
                            and button.text().replace("&", "") == "Add Images…"), None))
    state_seen = set()
    errors = []

    def drive_copy():
        try:
            menu = app.activePopupWidget()
            if isinstance(menu, QMenu) and "menu" not in state_seen:
                action = next(action for action in menu.actions() if action.text() == "Review Manager Result…")
                state_seen.add("menu")
                QTest.mouseClick(menu, Qt.LeftButton, pos=menu.actionGeometry(action).center())
            preview = next((w for w in app.topLevelWidgets()
                            if isinstance(w, IngestImportPreviewDialog) and w.isVisible()), None)
            if preview is None or "preview" in state_seen:
                return
            state_seen.add("preview")
            assert preview.plan.ready("copy") and not preview.plan.ready("move")
            assert preview.action_combo.currentData() == "copy"
            assert not (incoming / output.name).exists()
            assert preview.grab().save(str(tmp_path / "organizer-copy-preview.png"))
            click(preview.add_button)
        except Exception as exc:
            errors.append(exc)
            widget = app.activeModalWidget() or app.activePopupWidget()
            if widget is not None:
                widget.close()

    driver = qt_test_scope.own_timer(QTimer())
    driver.timeout.connect(drive_copy)
    driver.start(100)
    QTimer.singleShot(0, lambda: click(add))
    imported = incoming / output.name
    wait(lambda: errors or (imported.is_file() and imported.with_suffix(".tags.json").is_file()
                            and page._batch_task is None))
    driver.stop()
    if errors:
        raise errors[0]
    assert state_seen == {"menu", "preview"}
    assert selections == ["Choose a Manager generation receipt"]
    assert imported.read_bytes() == original[output]
    annotation = ImageRecord(imported).annotation
    assert annotation.source["generation_job"] == receipt["job_id"]
    assert annotation.review_status == "needs_review"
    assert all(path.read_bytes() == before for path, before in original.items())
