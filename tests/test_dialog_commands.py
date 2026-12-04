"""Dialog ribbons preserve scope and reveal commands without starting work."""
from unittest.mock import Mock

import pytest
from PySide6.QtWidgets import QDialog, QPushButton, QVBoxLayout, QWidget

from qt_app.command_bar import DialogCommandController, UiCommand, bind_source

pytestmark = pytest.mark.usefixtures("qt_test_scope")


def test_dialog_sections_preserve_explicit_order_and_search_only_reveals(qt_test_scope):
    dialog = QDialog()
    QVBoxLayout(dialog)
    called = Mock()
    revealed = Mock()
    command = UiCommand("preview", "Preview Download…", "Provider Evidence", callback=called)
    controller = DialogCommandController(dialog, "Models", [command],
        groups=["Local Models", "Provider Evidence", "Storage"],
        on_group_changed=revealed, initial_group="Local Models")
    qt_test_scope.show(dialog, size=(850, 350))
    assert [controller.bar.tabs.tabText(i) for i in range(3)] == ["Local Models", "Provider Evidence", "Storage"]
    assert revealed.call_args.args == ("Local Models",)
    controller.open_search(query="preview")
    qt_test_scope.settle()
    assert controller._search_dialog.results.count() == 1
    assert controller.bar._group == "Local Models"
    called.assert_not_called()
    result = next(c for c in controller.search_commands() if c.key == "dialog:find:preview")
    assert result.invoke()
    assert controller.bar._group == "Provider Evidence"
    called.assert_not_called()
    assert command.invoke()
    called.assert_called_once_with()


def test_moved_control_retains_original_parent_busy_gate(qt_test_scope):
    dialog = QDialog()
    layout = QVBoxLayout(dialog)
    pane = QWidget(dialog)
    QVBoxLayout(pane)
    source = QPushButton("Inspect File…", pane)
    pane.layout().addWidget(source)
    layout.addWidget(pane)
    called = Mock()
    source.clicked.connect(called)
    qt_test_scope.show(dialog, size=(800, 350))
    command = bind_source(dialog, "inspect", source, "Local Models", move=True)
    controller = DialogCommandController(dialog, "Models", [command])
    assert command.available()
    assert not source.isVisible()
    pane.setEnabled(False)
    assert not command.invoke()
    called.assert_not_called()
    pane.setEnabled(True)
    assert command.invoke()
    called.assert_called_once_with()
    controller.bar.tabs.setEnabled(False)
    assert not controller.select_group("Local Models")
    assert all(not c.available() for c in controller.search_commands())
    assert not command.invoke()
    assert called.call_count == 1


def test_literal_ampersand_keeps_section_identity_and_rendering(qt_test_scope):
    dialog = QDialog(); QVBoxLayout(dialog)
    controller = DialogCommandController(dialog, "Resolution", [],
        groups=["Policy", "Review & Resize"])
    qt_test_scope.show(dialog)
    assert controller.bar.tabs.tabText(1) == "Review && Resize"
    assert controller.select_group("Review & Resize")
    assert controller.bar._group == "Review & Resize"
    assert controller.search_commands()[1].label == "Review & Resize"
    assert not controller.bar.row_widget.isVisible()


def test_search_reveals_an_inactive_or_disabled_command_without_bypassing_it(qt_test_scope):
    dialog = QDialog(); QVBoxLayout(dialog)
    called = Mock()
    command = UiCommand("preview", "Preview Download…", "Provider Evidence",
                        callback=called, enabled=lambda: False,
                        reason="Select a provider file first.")
    controller = DialogCommandController(dialog, "Models", [command],
        groups=["Local Models", "Provider Evidence"])
    qt_test_scope.show(dialog)
    result = next(c for c in controller.search_commands() if c.key == "dialog:find:preview")
    assert result.invoke()
    assert controller.bar._group == "Provider Evidence"
    assert not command.invoke()
    called.assert_not_called()


def test_dialog_search_has_no_parent_commands_and_overflow_reveal_is_safe(qt_test_scope):
    parent = QDialog()
    QVBoxLayout(parent)
    outer = DialogCommandController(parent, "Parent", [UiCommand("delete", "Delete", "Home")])
    child = QDialog(parent)
    QVBoxLayout(child)
    called = Mock()
    commands = [UiCommand(str(i), "A Long Supporting Command " + str(i), "Tools", callback=called) for i in range(6)]
    inner = DialogCommandController(child, "Child", commands)
    qt_test_scope.show(child, size=(460, 250))
    assert inner.bar.overflow.isVisible()
    assert not any(c.label == "Delete" for c in inner.search_commands())
    assert inner.search_commands()[-1].invoke()
    called.assert_not_called()
    assert inner.bar.overflow.hasFocus()
    assert outer.bar._group == "Home"
