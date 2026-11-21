from types import SimpleNamespace


def test_image_entry_reopens_image_after_video_draft_selection(monkeypatch, qt_test_scope):
    from PySide6.QtCore import Signal
    from PySide6.QtWidgets import QDialog
    from qt_app.main_window import TagManagerWindow
    monkeypatch.setenv("TAG_MANAGER_UI_TEST", "1")
    window = qt_test_scope.show(TagManagerWindow())
    window.navigation.setCurrentRow(7)

    class Draft(QDialog):
        workspace_closed = Signal()
        _closed = False

    image, video = Draft(), Draft()
    page = window.generation_page
    page.add_workspace(image, media_type="image")
    page.add_workspace(video, media_type="video")
    assert page.active_workspace() is video
    window.open_generation_workspace()
    assert page.active_workspace() is image
    assert page.draft_choice.count() == 2
    assert window._generation_dialog is image
    page.remove_workspace(image)
    assert window._generation_dialog is None
    assert page.active_workspace() is video


def test_saved_setup_entry_is_image_only_and_requests_existing_browser(qt_test_scope):
    from qt_app.generation_page import GenerationPage

    page = qt_test_scope.show(GenerationPage())
    requested = []
    page.use_setup_requested.connect(lambda: requested.append(True))
    assert page.use_setup_button.isVisible()
    page.use_setup_button.click()
    assert requested == [True]
    page.media_choice.setCurrentIndex(page.media_choice.findData("video"))
    assert page.use_setup_button.isHidden()
    page.media_choice.setCurrentIndex(page.media_choice.findData("image"))
    assert page.use_setup_button.isVisible()


def test_video_draft_entry_is_visible_only_for_video_and_reuses_typed_loader(
    qt_test_scope, monkeypatch,
):
    from qt_app.generation_page import GenerationPage
    from qt_app import video_generation_workflow

    opened = []
    monkeypatch.setattr(video_generation_workflow, "choose_video_generation_draft",
                        opened.append)
    page = qt_test_scope.show(GenerationPage())
    assert page.open_video_draft_button.isHidden()
    page.media_choice.setCurrentIndex(page.media_choice.findData("video"))
    assert page.open_video_draft_button.isVisible()
    assert page.resume_button.isHidden()
    page.open_video_draft_button.click()
    assert opened == [page]
    page.media_choice.setCurrentIndex(page.media_choice.findData("image"))
    assert page.open_video_draft_button.isHidden()


def test_host_entry_controls_make_room_before_workspace_is_shown(qt_test_scope):
    from PySide6.QtCore import Signal
    from PySide6.QtWidgets import QDialog, QLabel, QVBoxLayout, QWidget
    from qt_app.generation_page import GenerationPage

    class Draft(QDialog):
        workspace_closed = Signal()

    host = QWidget()
    layout = QVBoxLayout(host)
    entry = QLabel("Choose a generation task")
    entry.setMinimumHeight(180)
    layout.addWidget(entry)
    page = GenerationPage(host)
    layout.addWidget(page)
    page.active_changed.connect(lambda workspace: entry.setVisible(workspace is None))
    host.resize(800, 360)
    qt_test_scope.show(host)
    starting_size = host.size()

    draft = Draft(host)
    draft.setMinimumHeight(220)
    page.add_workspace(draft)

    assert draft.isVisible()
    assert entry.isHidden()
    assert host.size() == starting_size
    page.remove_workspace(draft)
    assert entry.isVisible()
    assert host.size() == starting_size


def test_image_resume_entry_chooses_saved_draft_before_workspace(qt_test_scope, monkeypatch):
    from qt_app.generation_page import GenerationPage
    from qt_app import generation_workflow

    opened = []
    monkeypatch.setattr(generation_workflow, "choose_generation_draft", opened.append)
    page = qt_test_scope.show(GenerationPage())
    assert page.resume_button.isVisible()
    assert page.draft_choice.count() == 0
    page.resume_button.click()
    assert opened == [page]
    assert page.draft_choice.count() == 0


def test_results_generate_actions_menu_routes_resume_by_keyboard(qt_test_scope, monkeypatch):
    from PySide6.QtCore import QTimer, Qt, Signal
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QDialog
    from qt_app import generation_workflow
    from qt_app.generation_page import GenerationPage

    class Results(QDialog):
        workspace_closed = Signal()

        def is_results_view(self):
            return True

    resumed = []
    monkeypatch.setattr(generation_workflow, "choose_generation_draft", resumed.append)
    page = qt_test_scope.show(GenerationPage())
    workspace = Results()
    page.add_workspace(workspace)
    menu = page.generate_actions.menu()
    assert [action.text() for action in menu.actions() if action.isVisible()] == [
        "Start New Image…", "Resume Image Draft…", "Use Saved Setup…", "Create Generation Setup…",
    ]

    def choose_resume():
        menu.setActiveAction(menu.actions()[1])
        QTest.keyClick(menu, Qt.Key_Return)

    menu.aboutToShow.connect(lambda: QTimer.singleShot(0, choose_resume))
    page.generate_actions.setFocus()
    QTest.keyClick(page.generate_actions, Qt.Key_Space)
    assert resumed == [page]
    assert page.active_workspace() is workspace


def test_shutdown_drains_hidden_image_and_video_drafts():
    app()
    from PySide6.QtCore import Signal
    from PySide6.QtWidgets import QDialog
    from qt_app.generation_page import GenerationPage

    class Draft(QDialog):
        workspace_closed = Signal()
        background_work_finished = Signal()
        active = True
        requested = False
        def has_active_background_work(self):
            return self.active
        def request_background_shutdown(self):
            self.requested = True
            return False
        def finish(self):
            self.active = False
            self.background_work_finished.emit()

    page = GenerationPage()
    image, video = Draft(), Draft()
    page.add_workspace(image)
    page.add_workspace(video, media_type="video")
    done = []
    page.background_work_finished.connect(lambda: done.append(True))
    assert not page.request_background_shutdown()
    assert image.requested and video.requested
    image.finish()
    assert not done and page.has_active_background_work()
    video.finish()
    assert done == [True] and not page.has_active_background_work()
    page.close()


def app():
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


def test_generate_page_keeps_two_independent_drafts_and_switches_back():
    app()
    from PySide6.QtCore import Signal
    from PySide6.QtWidgets import QDialog
    from qt_app.generation_page import GenerationPage

    class Draft(QDialog):
        workspace_closed = Signal()

    page = GenerationPage()
    first, second = Draft(), Draft()
    page.add_workspace(first, label="New Image")
    page.add_workspace(second, label="Remix: clicked.png")
    assert page.draft_choice.count() == 2
    assert page.active_workspace() is second
    page.draft_choice.setCurrentIndex(0)
    assert page.active_workspace() is first
    assert page.workspaces.widget(1) is second
    page.media_choice.setCurrentIndex(page.media_choice.findData("video"))
    assert page.begin_button.isEnabled()
    assert page.active_workspace() is None
    assert page.draft_choice.count() == 2
    page.media_choice.setCurrentIndex(page.media_choice.findData("image"))
    page.task_choice.setCurrentIndex(page.task_choice.findData("upscale"))
    assert page.begin_button.isEnabled()
    assert page.task_choice.isHidden()
    page.task_choice.setCurrentIndex(page.task_choice.findData("new"))
    assert page.begin_button.isEnabled()
    page.close()


def test_media_switch_retains_drafts_and_never_routes_to_hidden_workspace():
    app()
    from PySide6.QtCore import Signal
    from PySide6.QtWidgets import QDialog
    from qt_app.generation_page import GenerationPage

    class Draft(QDialog):
        workspace_closed = Signal()

    page = GenerationPage()
    image, video = Draft(), Draft()
    page.add_workspace(image)
    page.add_workspace(video, label="Video", task="video", media_type="video")
    assert page.active_workspace() is video
    page.media_choice.setCurrentIndex(page.media_choice.findData("image"))
    assert page.active_workspace() is None
    page.show_workspace(image)
    assert page.active_workspace() is image
    page.show_workspace(video)
    assert page.media_choice.currentData() == "video"
    assert page.active_workspace() is video
    page.remove_workspace(video)
    assert page.active_workspace() is image
    assert page.draft_choice.count() == 1
    page.close()


def test_embedded_canonical_dialog_closes_without_closing_page(tmp_path, qt_test_scope):
    from shiboken6 import isValid
    from qt_app.generation_dialog import GenerationDialog
    from qt_app.generation_page import GenerationPage

    # remove_workspace queues deletion of the embedded dialog. processEvents
    # alone leaves that teardown pending for a later test's nested event loop.
    with qt_test_scope.__class__(qt_test_scope.app) as owned:
        page = GenerationPage()
        dialog = GenerationDialog(SimpleNamespace(), storage_root=tmp_path)
        page.add_workspace(dialog)
        assert page.active_workspace() is dialog
        dialog.reject()
        owned.app.processEvents()
        assert isValid(page)
        assert page.active_workspace() is None
        assert page.draft_choice.count() == 0
        page.close()
    assert not isValid(dialog)
    assert not isValid(page)


def test_source_linked_remix_cannot_submit_as_text_only_image(tmp_path):
    app()
    from qt_app.generation_dialog import GenerationDialog
    dialog = GenerationDialog(SimpleNamespace(), storage_root=tmp_path)
    dialog.remix_source = True
    dialog.prepared = {"valid": True}
    dialog.safety_ack.setChecked(True)
    dialog._update_actions()
    assert not dialog.submit_button.isEnabled()
    dialog.submit_reviewed()
    assert "cannot be submitted" in dialog.status.text()
    dialog.close()


def test_prompt_suggestion_search_reuses_names_without_writing_knowledge(tmp_path):
    app()
    from qt_app.generation_dialog import GenerationDialog
    record = SimpleNamespace(id="known", display="blue eyes")
    knowledge = SimpleNamespace(tags={"known": record}, identity_names=lambda item: (item.display, "azure eyes"))
    dialog = GenerationDialog(SimpleNamespace(), storage_root=tmp_path, prompt_knowledge=knowledge)
    dialog.prompt_tag_search.setText("azure")
    dialog._refresh_prompt_tags()
    assert dialog.prompt_tag_grid.count() == 1
    dialog._add_prompt_tag("blue eyes")
    assert dialog.positive.toPlainText() == "blue eyes"
    dialog.prompt_tag_target.setCurrentIndex(1)
    dialog._add_prompt_tag("blue eyes")
    assert dialog.negative.toPlainText() == "blue eyes"
    assert knowledge.tags == {"known": record}
    dialog.close()


def test_clicked_image_remix_action_is_scoped_to_readable_card(tmp_path):
    app()
    from qt_app.gallery import ImageCard
    card = ImageCard(tmp_path / "clicked.png")
    card.set_generation_actions(True)
    menu, actions = card._build_context_menu()
    assert actions["remix"].text() == "Remix This Image…"
    assert actions["remix"].isEnabled()
    menu.deleteLater()
    card.storage_readable = False
    menu, actions = card._build_context_menu()
    assert not actions["remix"].isEnabled()
    menu.deleteLater()
    card.close()


def test_remix_source_without_sidecar_keeps_missing_knowledge_unknown(tmp_path):
    from PIL import Image
    from qt_app.generation_workflow import _source_identity
    image = tmp_path / "source.png"
    Image.new("RGB", (8, 8)).save(image)
    identity = _source_identity((image,))
    assert len(identity["collection"][0]["image_sha256"]) == 64
    assert identity["collection"][0]["knowledge_sha256"] is None
