from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QAbstractButton
import pytest


def test_main_window_seals_worker_constructed_authority_on_gui_adoption(monkeypatch, qt_test_scope):
    from threading import Thread, get_ident
    from core import AppSettings, AppState
    from qt_app.main_window import TagManagerWindow
    monkeypatch.setenv("TAG_MANAGER_UI_TEST", "1")
    settings = AppSettings()
    settings.check_dependencies_on_startup = False
    built, errors = [], []
    def construct():
        try: built.append(AppState(settings=settings))
        except Exception as failure: errors.append(failure)
    thread = Thread(target=construct); thread.start(); thread.join(30)
    assert not thread.is_alive() and not errors and len(built) == 1
    state = built[0]
    assert state._knowledge_authority_thread != get_ident()
    assert not state._knowledge_authority_thread_bound
    window = qt_test_scope.show(TagManagerWindow(settings=settings, state=state, genuinely_new_profile=False))
    assert window.state is state and state._knowledge_authority_thread_bound
    assert state._knowledge_authority_thread == get_ident()


def test_whole_app_command_homes_preserve_primaries_and_retire_duplicates(monkeypatch,qt_test_scope):
    monkeypatch.setenv("TAG_MANAGER_UI_TEST","1")
    from qt_app.main_window import TagManagerWindow
    window=qt_test_scope.show(TagManagerWindow())
    assert not window.menuBar().isVisible()
    for index in range(7):
        window._ensure_page(index)
        window.stack.setCurrentIndex(index);qt_test_scope.settle()
        window.command_controller.refresh();qt_test_scope.settle()
        commands=window.command_bar._commands
        commands=commands+[child for command in commands for child in command.children]
        keys=[command.key for command in commands]
        assert len(keys)==len(set(keys))
        assert any(command.group=="Help" for command in commands)
        assert window.command_bar.isVisible()
        page=window.stack.currentWidget()
        from qt_app.components import PageHeader
        header=page.findChild(PageHeader)
        assert header.title.isHidden()
        assert page.accessibleName()==window.PAGE_NAMES[index]
        if header.subtitle.isHidden() and not header.actions.count():
            assert header.height()<=4
        for source in page.findChildren(QAbstractButton):
            if source.property("commandBarOwned"):
                assert not source.isVisible()
                if source is getattr(page,"library_actions",None):
                    represented={command.source for command in commands}
                    assert all(action.isSeparator() or action in represented for action in source.menu().actions())
                else:
                    assert sum(command.source is source for command in commands)==1
        primaries={1:("organize_button",),3:("conflict_button","safe_button"),4:("knowledge_new_button",)}
        for attr in primaries.get(index,()):
            source=getattr(page,attr)
            assert not source.property("commandBarOwned"),attr
            assert not any(command.source is source for command in commands),attr
    assert not window.setup_page.settings_navigation.search.isVisible()
    assert not window.automation_page.settings_navigation.search.isVisible()


def test_search_preserves_lazy_pages_and_has_one_result_per_command(monkeypatch,qt_test_scope):
    monkeypatch.setenv("TAG_MANAGER_UI_TEST","1")
    from qt_app.main_window import TagManagerWindow
    window=qt_test_scope.show(TagManagerWindow())
    before=tuple(hasattr(window,name) for name in ("setup_page","automation_page"))
    commands=window.command_controller.search_commands()
    assert tuple(hasattr(window,name) for name in ("setup_page","automation_page"))==before
    keys=[command.key for command in commands]
    assert len(keys)==len(set(keys))
    window.command_controller.open_search()
    palette=window.command_controller._search_dialog
    palette.search.setText("backup")
    qt_test_scope.settle()
    assert tuple(hasattr(window,name) for name in ("setup_page","automation_page"))==before
    palette.close()


def test_dataset_planning_launchers_have_one_ribbon_home_and_keep_handlers(monkeypatch,qt_test_scope):
    from unittest.mock import Mock
    from qt_app.dataset_page import DatasetPage
    from qt_app.main_window import TagManagerWindow
    monkeypatch.setenv("TAG_MANAGER_UI_TEST","1")
    callbacks={name:Mock() for name in ("open_concept_groups","plan_generation_from_selection","plan_new_generation","open_training_section")}
    for name,callback in callbacks.items():monkeypatch.setattr(DatasetPage,name,callback)
    window=qt_test_scope.show(TagManagerWindow())
    window.navigation.setCurrentRow(2);qt_test_scope.settle()
    page=window.dataset_page;controller=window.command_controller
    assert not page.concept_add_button.isEnabled()
    assert not page.generation_selection_button.isEnabled()
    assert not page.training_rules_button.isEnabled()
    assert page.training_resume_button.isEnabled()
    assert page.generation_new_button.isEnabled()
    assert page.workflow_tabs.indexOf(page.training_goal_page)==-1
    assert page.workflow_tabs.indexOf(page.generation_goal_page)==-1
    original_view=page.workflow_tabs.currentWidget()
    page.batch_selected={"synthetic-selected.png"}
    for attr,group,handler in (
        ("concept_groups_button","Training","open_concept_groups"),
        ("training_resume_button","Training","open_training_section"),
        ("generation_selection_button","Generate","plan_generation_from_selection"),
        ("generation_new_button","Generate","plan_new_generation"),
    ):
        source=getattr(page,attr)
        matches=[c for c in controller.search_commands() if c.source is source]
        assert len(matches)==1 and matches[0].group==group and not matches[0].reveal
        assert not source.isVisible() and source.property("commandBarOwned")
        source.setEnabled(False)
        assert not matches[0].invoke()
        callbacks[handler].assert_not_called()
        source.setEnabled(True)
        assert matches[0].invoke()
        callbacks[handler].assert_called_once()
    for kind,group in (("training","Training"),("generation","Generate")):
        controller._show_dataset_goal(kind)
        assert controller.bar.tabs.tabText(controller.bar.tabs.currentIndex())==group
    assert page.workflow_tabs.currentWidget() is original_view
    assert page.batch_selected=={"synthetic-selected.png"}
    assert not any(c.key in {"primary:2:training_plan_button","primary:2:generation_selection_button","primary:2:generation_new_button"} for c in controller.search_commands())
    training=[c for c in controller.bar._commands if c.group=="Training"]
    assert [c.section for c in training]==["Collections","Collections","Workspace","Captions"]
    assert [c.label for c in training[:2]]==["Training Collections…","Add to Collection…"]
    assert not any(c.source is page.training_plan_button for c in controller.search_commands())
    assert next(c for c in controller.bar._commands if c.source is page.training_resume_button).label=="Open Training"


def test_dataset_workspace_handoffs_preserve_scope_without_starting_work():
    from types import SimpleNamespace
    from unittest.mock import Mock
    from qt_app.dataset_page import DatasetPage

    shell=SimpleNamespace(open_training_workspace=Mock(),open_generation_workspace=Mock())
    page=SimpleNamespace(window=lambda:shell,batch_selected={"selected.png"},
                         resume_training_dataset_draft=Mock())
    DatasetPage.open_training_section(page)
    DatasetPage.plan_new_generation(page)
    shell.open_training_workspace.assert_called_once_with()
    shell.open_generation_workspace.assert_called_once_with()
    page.resume_training_dataset_draft.assert_not_called()
    assert page.batch_selected=={"selected.png"}


def test_recycle_handoff_freezes_exact_records_until_dataset_is_ready(monkeypatch):
    from types import SimpleNamespace
    from unittest.mock import Mock
    from qt_app.main_window import TagManagerWindow

    queued=[]
    shell=SimpleNamespace(navigation=Mock(),dataset_page=SimpleNamespace(open_recycle_bin=Mock()))
    monkeypatch.setattr(TagManagerWindow,"_queue_dataset_page_action",lambda owner,action:queued.append(action))
    records=["first-record","second-record"]
    TagManagerWindow.open_recycle_records(shell,records)
    records[:]=["unrelated-later-record"]
    shell.navigation.setCurrentRow.assert_called_once_with(2)
    shell.dataset_page.open_recycle_bin.assert_not_called()
    queued[0]()
    shell.dataset_page.open_recycle_bin.assert_called_once_with(record_ids=("first-record","second-record"))


def test_settings_result_reveals_control_and_keeps_value(monkeypatch,qt_test_scope):
    monkeypatch.setenv("TAG_MANAGER_UI_TEST","1")
    from qt_app.main_window import TagManagerWindow
    window=qt_test_scope.show(TagManagerWindow())
    window._ensure_page(6)
    navigator=window.setup_page.settings_navigation
    destination=next(d for d in navigator.destinations() if d.control is not None)
    calls=[]
    original=navigator.activate_destination
    monkeypatch.setattr(navigator,"activate_destination",lambda d:(calls.append(d),original(d)))
    commands=window.command_controller._setting_commands()
    command=next(c for c in commands if c.label==destination.label and c.reveal)
    assert command.invoke()
    qt_test_scope.settle()
    assert calls==[destination]
    assert window.stack.currentIndex()==6
    assert destination.control.isVisible()


def test_lazy_settings_palette_roundtrip_preserves_query(monkeypatch,qt_test_scope):
    monkeypatch.setenv("TAG_MANAGER_UI_TEST","1")
    from qt_app.main_window import TagManagerWindow
    window=qt_test_scope.show(TagManagerWindow())
    controller=window.command_controller
    assert not hasattr(window,"setup_page")
    controller.open_search(query="theme")
    first=controller._search_dialog
    row=next(i for i in range(first.results.count()) if first.results.item(i).data(Qt.UserRole)=="settings:open:6")
    first.results.setCurrentRow(row)
    first.activate_current();qt_test_scope.settle()
    second=controller._search_dialog
    assert second is not None and second is not first and second.isVisible()
    assert second.search.text()=="theme"
    assert window.stack.currentIndex()==6
    assert any(str(second.results.item(i).data(Qt.UserRole)).startswith("settings:6:") for i in range(second.results.count()))


def test_primary_search_reveals_without_starting_work(monkeypatch,qt_test_scope):
    from unittest.mock import Mock
    monkeypatch.setenv("TAG_MANAGER_UI_TEST","1")
    from qt_app.main_window import TagManagerWindow
    window=qt_test_scope.show(TagManagerWindow())
    window.navigation.setCurrentRow(3);qt_test_scope.settle()
    source=window.review_page.conflict_button
    source.setEnabled(True)
    clicked=Mock();source.clicked.connect(clicked)
    command=next(c for c in window.command_controller.search_commands() if c.key=="primary:3:conflict_button")
    assert command.reveal and command.invoke()
    qt_test_scope.settle()
    assert source.isVisible()
    clicked.assert_not_called()


def test_add_images_has_one_default_home_and_preserves_both_picker_handlers(monkeypatch,qt_test_scope):
    from unittest.mock import Mock
    from qt_app.ingest_page import IngestPage
    from qt_app.main_window import TagManagerWindow
    monkeypatch.setenv("TAG_MANAGER_UI_TEST","1")
    files=Mock();folder=Mock()
    monkeypatch.setattr(IngestPage,"choose_ingest_image_files",files)
    monkeypatch.setattr(IngestPage,"choose_ingest_image_folder",folder)
    window=qt_test_scope.show(TagManagerWindow())
    window.navigation.setCurrentRow(1);qt_test_scope.settle()
    page=window.ingest_page;bar=window.command_bar
    commands=[c for c in bar._commands if c.source is page.add_images_button]
    assert len(commands)==1 and commands[0].group=="Home"
    assert page.add_images_button.property("commandBarOwned")
    assert not page.add_images_button.isVisible()
    assert bar.tabs.tabText(bar.tabs.currentIndex())=="Home"
    button=next(b for c,b in bar._buttons if c is commands[0])
    assert button.isVisible()
    menu=button.menu();menu.aboutToShow.emit()
    assert [a.text() for a in menu.actions()]==["Choose Image Files…","Choose Folder…"]
    menu.actions()[0].trigger();menu.actions()[1].trigger()
    files.assert_called_once();folder.assert_called_once()
    page.add_images_button.setEnabled(False)
    bar.refresh_state()
    assert not commands[0].available()
    assert not button.isEnabled()
    search=window.command_controller.search_commands()
    for source in (page.add_image_files_action,page.add_image_folder_action):
        assert sum(c.source is source for c in search)==1
    assert not any(c.key=="primary:1:add_images_button" for c in search)


@pytest.mark.parametrize("index",[1,2])
def test_resolution_commands_preserve_filter_review_and_one_home(monkeypatch,qt_test_scope,index,tmp_path):
    monkeypatch.setenv("TAG_MANAGER_UI_TEST","1")
    from unittest.mock import Mock
    from qt_app.main_window import TagManagerWindow
    from core.resolution_policy import ResolutionState
    import qt_app.resolution_dialog as resolution_dialog
    review=Mock()
    monkeypatch.setattr(resolution_dialog,"open_resolution_workspace",review)
    window=qt_test_scope.show(TagManagerWindow())
    window.navigation.setCurrentRow(index);qt_test_scope.settle()
    page=window.stack.currentWidget();resolution=page.resolution_filter
    bar=window.command_bar
    bar.tabs.setCurrentIndex(next(i for i in range(bar.tabs.count()) if bar.tabs.tabText(i)=="Resolution"))
    assert not any(c.key==f"{index}:resolution_filter" for c in bar._commands)
    reviewing=next(c for c in bar._commands if c.key==f"{index}:resolution_review")
    assert not resolution.combo.isHidden() and not resolution.review_button.isVisible()
    assert sum(c.source is resolution.review_button for c in bar._commands)==1
    resolution.combo.setCurrentIndex(1);bar.refresh_state()
    assert resolution.selected_state()==ResolutionState.BELOW_PREFERRED.value
    assert "Below Preferred" in page.filter_panel._chips["Resolution"].text()
    # Dataset hides the entire gallery until a library is loaded; the active
    # scope must remain visible within that gallery when it is presented.
    assert resolution.combo.isVisibleTo(page.filter_panel)
    search=window.command_controller.search_commands()
    assert not hasattr(resolution,"command_menu")
    expected=[tmp_path/"selected.png"]
    resolution.set_review_scope_provider(lambda:expected)
    assert reviewing.invoke()
    assert review.call_args.kwargs["paths"]==tuple(expected)
    expected=[tmp_path/"filtered.png",tmp_path/"other.png"]
    assert reviewing.invoke()
    assert review.call_args.kwargs["paths"]==tuple(expected)
    # A cleared filter restores the full current result scope through the same combo.
    page.filter_panel._chips["Resolution"].click()
    assert resolution.selected_state()=="" and not resolution.isHidden()


@pytest.mark.parametrize("index",[1,2])
def test_summary_command_label_tracks_visibility(monkeypatch,qt_test_scope,index,tmp_path):
    monkeypatch.setenv("TAG_MANAGER_UI_TEST","1")
    from qt_app.main_window import TagManagerWindow
    window=qt_test_scope.show(TagManagerWindow())
    window.navigation.setCurrentRow(index);qt_test_scope.settle()
    page=window.stack.currentWidget()
    if index == 1:
        # First-use Ingest correctly disables summary commands without images.
        # This is command component evidence; populate its scope before dispatch.
        if page._no_ingest_folder:
            assert not page.summary_visibility_button.isEnabled()
        page.images=[tmp_path / "synthetic-summary.png"]
        page._sync_empty_inventory_presentation()
    command=next(c for c in window.command_bar._commands if c.source is page.summary_visibility_button)
    bar=window.command_bar
    bar.tabs.setCurrentIndex(next(i for i in range(bar.tabs.count()) if bar.tabs.tabText(i)=="View"))
    button=next(b for c,b in bar._buttons if c is command)
    def check_label():
        bar.refresh_state()
        expected="Hide Summary" if page._summary_visible else "Show Summary"
        assert command.label==button.text()==button.accessibleName()==expected
        assert next(c for c in window.command_controller.search_commands() if c.key==command.key).label==expected
    check_label()
    before=page._summary_visible
    assert command.source.isChecked() is (not before)
    assert command.invoke()
    assert page._summary_visible is (not before)
    assert command.source.isChecked() is before
    check_label()
    assert command.invoke()
    assert page._summary_visible is before
    check_label()


@pytest.mark.parametrize("active_placeholder",[False,True])
def test_lazy_dataset_page_swap_refreshes_only_final_command_context(
    monkeypatch,qt_test_scope,active_placeholder,
):
    monkeypatch.setenv("TAG_MANAGER_UI_TEST","1")
    from qt_app.main_window import TagManagerWindow

    window=qt_test_scope.show(TagManagerWindow())
    placeholder=window.stack.widget(2)
    previous=window.stack.currentWidget()
    if active_placeholder:
        window.stack.setCurrentIndex(2)
        previous=placeholder
    changed=[]
    window.stack.currentChanged.connect(changed.append)
    refreshed=[]
    original_set_commands=window.command_bar.set_commands
    def record_commands(context,commands,**kwargs):
        refreshed.append(context)
        return original_set_commands(context,commands,**kwargs)
    monkeypatch.setattr(window.command_bar,"set_commands",record_commands)

    window._ensure_page(2)

    page=window.dataset_page
    assert window.stack.count()==len(window.PAGE_NAMES)
    assert window.stack.widget(2) is page
    assert window.stack.currentWidget() is (page if active_placeholder else previous)
    assert window.stack.indexOf(placeholder)==-1
    assert changed==[]
    assert refreshed==["Dataset" if active_placeholder else "Dashboard"]
    if not active_placeholder:
        window.navigation.setCurrentRow(2)
        qt_test_scope.settle()
    assert window.stack.currentWidget() is page
    assert window.command_bar._context=="Dataset"
    assert any(
        command.source is page.training_resume_button
        for command in window.command_bar._commands
    )
    before=len(refreshed)
    window._ensure_page(2)
    assert window.dataset_page is page
    assert len(refreshed)==before
def test_normal_startup_retains_commands_under_collection(monkeypatch, qt_test_scope):
    """Use normal lazy shell construction, isolated by the pytest profile."""
    import gc
    from shiboken6 import isValid
    from core.settings import AppSettings
    from qt_app.main_window import TagManagerWindow
    from qt_app.theme import apply_theme
    from qt_app.notification_trace import install_notification_trace
    import logging
    monkeypatch.delenv("TAG_MANAGER_UI_TEST", raising=False)
    settings = AppSettings()
    settings.check_dependencies_on_startup = False
    settings.check_updates_on_startup = False
    apply_theme(qt_test_scope.app, settings.ui_theme, settings.color_blind_mode)
    trace = install_notification_trace(qt_test_scope.app, logging.getLogger("synthetic-startup"))
    monkeypatch.setattr(TagManagerWindow, "restore_library", lambda self: None)
    monkeypatch.setattr(TagManagerWindow, "_maintain_ai_runtimes", lambda self: None)
    thresholds = gc.get_threshold()
    try:
        gc.set_threshold(10, 1, 1)
        window = qt_test_scope.show(TagManagerWindow(settings=settings, genuinely_new_profile=False))
        gc.collect()
        assert all(isValid(menu) for menu in window._application_menus)
        exit_action = next(action for action in window.command_controller.file_actions
                           if action.text() == "Exit")
        exit_calls = []
        exit_action.triggered.disconnect()
        exit_action.triggered.connect(lambda: exit_calls.append(True))
        for group in ("File", "Help", "Home"):
            window.command_bar.select_group(group)
            qt_test_scope.settle()
            assert all(isValid(action) for action in
                       window.command_controller.file_actions + window.command_controller.help_actions)
        exit_command = next(command for command in window.command_controller._global_commands(0)
                            if command.source is exit_action)
        assert exit_command.invoke() and exit_calls == [True]
    finally:
        gc.set_threshold(*thresholds)
        qt_test_scope.app.removeEventFilter(trace)
        trace.deleteLater()
