from unittest.mock import Mock

import pytest
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QAction
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog, QHBoxLayout, QMenu, QPushButton

from qt_app.command_bar import CommandBar, CommandSearchDialog, UiCommand


pytestmark = pytest.mark.usefixtures("qt_test_scope")


def test_ui_command_rechecks_enabled_state_before_each_dispatch(qt_test_scope):
    allowed = False
    callback = Mock()
    command = UiCommand(
        "refresh", "Refresh", "Home", callback=callback,
        enabled=lambda: allowed,
    )

    assert not command.available()
    assert not command.invoke()
    callback.assert_not_called()

    allowed = True
    assert command.available()
    assert command.invoke()
    callback.assert_called_once_with()


def test_command_button_mirrors_original_checked_state_and_dispatches_source(qt_test_scope):
    bar = CommandBar()
    source = QPushButton("Apply Blur", bar)
    source.setCheckable(True)
    source.setChecked(True)
    dispatched = Mock()
    source.clicked.connect(dispatched)
    bar.set_commands("Dataset", [UiCommand("blur", "Apply Blur", "View", source=source)])
    qt_test_scope.show(bar, size=(700, 150))

    command, button = bar._buttons[0]
    assert command.source is source
    assert button.isCheckable() and button.isChecked()
    QTest.mouseClick(button, Qt.LeftButton)
    qt_test_scope.settle()

    assert not source.isChecked()
    assert not button.isChecked()
    dispatched.assert_called_once_with()


def test_command_menu_preserves_original_dispatch_and_rechecks_parent(qt_test_scope):
    bar = CommandBar()
    source = QAction("Choose Export", bar)
    menu = QMenu(bar)
    original=menu.addAction("Folder")
    dispatched=Mock()
    original.triggered.connect(dispatched)
    source.setMenu(menu)
    command = UiCommand("export", "Choose Export", "File", source=source)
    bar.set_commands("Dataset", [command])
    qt_test_scope.show(bar, size=(700, 150))

    assert command.available()
    assert command.menu() is menu
    proxy=bar._buttons[0][1].menu()
    proxy.aboutToShow.emit()
    assert [a.text() for a in proxy.actions()]==["Folder"]
    proxy.actions()[0].trigger()
    dispatched.assert_called_once_with()
    source.setEnabled(False)
    proxy.actions()[0].trigger()
    dispatched.assert_called_once_with()
    proxy.aboutToShow.emit()
    assert not proxy.actions()
    source.setEnabled(True)
    assert bar._buttons[0][1].isEnabled()


def test_command_search_typing_only_filters_and_never_dispatches(qt_test_scope):
    dispatched = Mock()
    dialog = CommandSearchDialog([
        UiCommand("refresh", "Refresh Library", "Home", callback=dispatched),
    ], "Dataset")
    qt_test_scope.show(dialog, size=(700, 480))

    QTest.keyClicks(dialog.search, "refresh")
    qt_test_scope.settle()

    assert dialog.results.count() == 1
    dispatched.assert_not_called()


def test_typo_finds_disabled_action_with_reason_and_enter_rejects_it(qt_test_scope):
    dispatched = Mock()
    reason = "Select at least one image first."
    dialog = CommandSearchDialog([
        UiCommand(
            "refresh", "Refresh Library", "Home", callback=dispatched,
            enabled=lambda: False, reason=reason,
        ),
    ], "Dataset", query="refersh")
    qt_test_scope.show(dialog, size=(700, 480))

    assert dialog.results.count() == 1
    item = dialog.results.item(0)
    assert "Unavailable" in item.text()
    assert item.toolTip() == reason
    assert dialog.detail.text() == reason
    assert not dialog.open_button.isEnabled()
    QTest.keyClick(dialog.search, Qt.Key_Return)
    qt_test_scope.settle()

    dispatched.assert_not_called()
    assert dialog.result() == 0


def test_enter_activation_schedules_one_dispatch_and_closes_first(qt_test_scope):
    observations = []
    dialog = None

    def dispatch():
        observations.append(dialog.result())

    dialog = CommandSearchDialog([
        UiCommand("refresh", "Refresh Library", "Home", callback=dispatch),
    ], "Dataset", query="refresh")
    qt_test_scope.show(dialog, size=(700, 480))

    QTest.keyClick(dialog.search, Qt.Key_Return)
    qt_test_scope.settle()

    assert observations == [QDialog.Accepted]


def test_empty_search_result_disables_open_and_explains_recovery(qt_test_scope):
    dialog = CommandSearchDialog([
        UiCommand("refresh", "Refresh Library", "Home", callback=Mock()),
    ], "Dataset", query="unrelated phrase")
    qt_test_scope.show(dialog, size=(700, 480))

    assert dialog.results.count() == 0
    assert not dialog.open_button.isEnabled()
    assert "shorter phrase" in dialog.detail.text()


def test_search_up_and_down_move_selection_without_dispatch(qt_test_scope):
    dispatched = Mock()
    dialog = CommandSearchDialog([
        UiCommand("library", "Open Library", "Home", callback=dispatched),
        UiCommand("logs", "Open Logs", "Help", callback=dispatched),
        UiCommand("folder", "Open Folder", "File", callback=dispatched),
    ], "Dataset", query="open")
    qt_test_scope.show(dialog, size=(700, 480))

    assert dialog.results.currentRow() == 0
    QTest.keyClick(dialog.search, Qt.Key_Down)
    assert dialog.results.currentRow() == 1
    QTest.keyClick(dialog.search, Qt.Key_Up)
    assert dialog.results.currentRow() == 0
    dispatched.assert_not_called()


def test_narrow_command_bar_keeps_one_row_and_every_command_reachable(qt_test_scope):
    commands = [
        UiCommand(f"command-{index}", f"Supporting Command {index}", "Home", callback=Mock(),section=f"Section {index//2}")
        for index in range(8)
    ]
    bar = CommandBar()
    bar.set_commands("Dataset", commands)
    qt_test_scope.show(bar, size=(390, 150))

    assert isinstance(bar.row, QHBoxLayout)
    visible = {
        command.label for command, button in bar._buttons if button.isVisible()
    }
    overflow = {action.text() for action in bar.overflow_menu.actions() if not action.isSeparator()}
    assert bar.overflow.isVisible()
    assert overflow
    assert visible | overflow == {command.label for command in commands}
    assert visible.isdisjoint(overflow)
    assert len({button.y() for _command, button in bar._buttons if button.isVisible()}) <= 1
    bar.row_widget.setFixedWidth(100)
    bar.refresh_state()
    commands[-1].label="Show Summary"
    bar.refresh_state()
    assert "Show Summary" in {action.text() for action in bar.overflow_menu.actions()}
    assert "Supporting Command 7" not in {action.text() for action in bar.overflow_menu.actions()}


def test_command_bar_visible_limit_keeps_secondary_actions_in_overflow(qt_test_scope):
    commands = [UiCommand(f"action-{index}", f"Action {index}", "Local Models", callback=Mock())
                for index in range(7)]
    bar = CommandBar()
    bar.visible_limits = {"Local Models": 3}
    bar.set_commands("Models", commands)
    qt_test_scope.show(bar, size=(1920, 100))

    assert bar.width() <= 1920
    assert [command.key for command, button in bar._buttons if button.isVisible()] == [
        "action-0", "action-1", "action-2"]
    assert [action.text() for action in bar.overflow_menu.actions() if not action.isSeparator()] == [
        f"Action {index}" for index in range(3, 7)]
    assert bar.overflow.isVisible()
    expert_action = next(action for action in bar.overflow_menu.actions()
                         if action.text() == "Action 5")
    menu_opened = []
    def click_expert():
        menu_opened.append(bar.overflow_menu.isVisible())
        QTest.mouseClick(bar.overflow_menu, Qt.LeftButton,
                         pos=bar.overflow_menu.actionGeometry(expert_action).center())
    QTimer.singleShot(0, click_expert)
    QTest.mouseClick(bar.overflow, Qt.LeftButton)
    assert menu_opened == [True]
    commands[5].callback.assert_called_once_with()


def test_command_tabs_remember_each_workspace_group(qt_test_scope):
    dataset = [
        UiCommand("browse", "Browse", "Home"),
        UiCommand("prepare-options", "Prepare Options", "Prepare"),
    ]
    ingest = [
        UiCommand("add-files", "Add Files", "Home"),
        UiCommand("import-options", "Import Options", "Import"),
    ]
    bar = CommandBar()
    qt_test_scope.show(bar, size=(700, 150))

    bar.set_commands("Dataset", dataset)
    bar.tabs.setCurrentIndex(1)
    assert bar.tabs.tabText(bar.tabs.currentIndex()) == "Prepare"
    bar.set_commands("Ingest", ingest)
    assert bar.tabs.tabText(bar.tabs.currentIndex()) == "Home"
    bar.tabs.setCurrentIndex(1)
    assert bar.tabs.tabText(bar.tabs.currentIndex()) == "Import"
    bar.set_commands("Dataset", dataset)

    assert bar.tabs.tabText(bar.tabs.currentIndex()) == "Prepare"
    assert [command.key for command, _button in bar._buttons] == ["prepare-options"]
