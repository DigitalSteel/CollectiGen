from __future__ import annotations

from PySide6.QtWidgets import QApplication, QPushButton, QWidget


def _app(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    return QApplication.instance() or QApplication([])


class _ReviewPage(QWidget):
    def __init__(self):
        super().__init__()
        self.calls = []
        self.conflict_button = QPushButton("Conflicts && Guided Checks…", self)
        self.safe_button = QPushButton("Review Safe Tag Changes…", self)
        self.recheck_button = QPushButton("Recheck Questions…", self)
        for key, button in (
            ("conflict", self.conflict_button),
            ("safe", self.safe_button),
            ("recheck", self.recheck_button),
        ):
            button.clicked.connect(lambda checked=False, name=key: self.calls.append(name))


class _AutomationPage(QWidget):
    def __init__(self):
        super().__init__()
        self.calls = []
        self.resolution_policy_button = QPushButton(
            "Resolution Policy & Automatic Resizing…", self,
        )
        self.resolution_policy_button.clicked.connect(lambda: self.calls.append("resolution"))


def test_review_recheck_moves_once_and_primary_controls_remain_local(monkeypatch):
    app = _app(monkeypatch)
    from qt_app.secondary_workspace_commands import secondary_commands

    page = _ReviewPage()
    page.show(); app.processEvents()
    commands = secondary_commands(None, page, 3)
    assert [command.key for command in commands] == ["review.recheck"]
    assert all(command.source.parent() is page._command_source_holder for command in commands)
    assert all(not command.source.isVisible() for command in commands)
    assert all(not command.source.isHidden() for command in commands)
    assert page.conflict_button.parent() is page and page.conflict_button.isVisible()
    assert page.safe_button.parent() is page and page.safe_button.isVisible()
    assert commands[0].invoke()
    assert page.calls == ["recheck"]


def test_disabled_source_refuses_dispatch_and_page_indexes_stay_scoped(monkeypatch):
    app = _app(monkeypatch)
    from qt_app.secondary_workspace_commands import secondary_commands

    review = _ReviewPage()
    review.show(); app.processEvents()
    command = secondary_commands(None, review, 3)[0]
    review.recheck_button.setEnabled(False)
    assert not command.invoke()
    assert review.calls == []
    assert secondary_commands(None, QWidget(), 0) == []
    assert secondary_commands(None, QWidget(), 6) == []


def test_knowledge_stays_local_and_automation_registers_resolution_policy(monkeypatch):
    app = _app(monkeypatch)
    from qt_app.secondary_workspace_commands import secondary_commands

    assert secondary_commands(None, QWidget(), 4) == []

    automation = _AutomationPage()
    automation.show(); app.processEvents()
    commands = secondary_commands(None, automation, 5)
    assert [command.key for command in commands] == ["automation.resolution_policy"]
    assert commands[0].group == "Settings"
    assert commands[0].invoke()
    assert automation.calls == ["resolution"]


def test_knowledge_groups_rebuild_original_actions_and_do_not_duplicate_callbacks(qt_test_scope):
    from PySide6.QtWidgets import QMenu, QToolButton
    from qt_app.secondary_workspace_commands import secondary_commands

    page = QWidget()
    original = page.knowledge_more_button = QToolButton(page)
    menu = QMenu(original); original.setMenu(menu)
    calls = []
    def populate():
        menu.clear()
        menu.addAction("Manage Relationships…", lambda: calls.append("relationships"))
        menu.addAction("Review Safe Fixes…", lambda: calls.append("fixes"))
        menu.addAction("Save Current View…", lambda: calls.append("save"))
    menu.aboutToShow.connect(populate)
    qt_test_scope.show(page)
    commands = secondary_commands(None, page, 4)
    assert not original.isVisible()
    for label, expected in (("Relationships…", "relationships"), ("Maintenance…", "fixes"), ("Relationships…", "relationships")):
        command = next(c for c in commands if c.label == label)
        current = command.menu()
        current.aboutToShow.emit()
        assert len(current.actions()) == 1
        current.actions()[0].trigger()
        assert calls[-1] == expected
    assert calls == ["relationships", "fixes", "relationships"]
    assert all(c.source.property("commandSearchMenuOnly") for c in commands)


def test_automation_launchers_keep_single_home_and_original_gates(qt_test_scope):
    from PySide6.QtWidgets import QTabWidget, QVBoxLayout
    from qt_app.secondary_workspace_commands import secondary_commands

    page = QWidget(); QVBoxLayout(page)
    page.value_sections = QTabWidget(); page.layout().addWidget(page.value_sections)
    content = QWidget(); QVBoxLayout(content); page.value_sections.addTab(content, "Templates")
    packs = QWidget(); QVBoxLayout(packs); page.value_sections.addTab(packs, "Knowledge Packs")
    calls = []
    for attribute, owner in (("discover_templates_button",content), ("build_template_button",content),
                             ("import_knowledge_pack_button",packs), ("export_knowledge_pack_button",packs)):
        button = QPushButton(attribute, owner); owner.layout().addWidget(button)
        button.clicked.connect(lambda _checked=False, key=attribute: calls.append(key))
        setattr(page, attribute, button)
    qt_test_scope.show(page)
    commands = secondary_commands(None, page, 5)
    assert [c.group for c in commands] == ["Templates", "Templates", "Knowledge Packs", "Knowledge Packs"]
    assert not page.value_sections.isTabVisible(1)
    assert all(not c.source.isVisible() for c in commands)
    assert commands[-1].invoke()
    assert calls == ["export_knowledge_pack_button"]
    packs.setEnabled(False)
    assert not commands[-1].invoke()
    assert len(calls) == 1


def test_ribbon_deep_links_reveal_owner_and_respect_cancelled_navigation():
    from types import SimpleNamespace
    from unittest.mock import Mock
    from qt_app.workspace_commands import WorkspaceCommandController
    from qt_app.automation_page import AutomationPage
    from qt_app.pages import SetupPage

    stack = SimpleNamespace(currentIndex=Mock(return_value=2))
    controller = SimpleNamespace(
        window=SimpleNamespace(stack=stack, navigation=SimpleNamespace(setCurrentRow=Mock())),
        refresh=Mock(), bar=SimpleNamespace(select_group=Mock(return_value=True)))
    assert not WorkspaceCommandController.reveal_group(controller, 5, "Knowledge Packs")
    controller.refresh.assert_not_called()
    controller.bar.select_group.assert_not_called()
    stack.currentIndex.return_value = 5
    assert WorkspaceCommandController.reveal_group(controller, 5, "Knowledge Packs")
    controller.refresh.assert_called_once_with()
    controller.bar.select_group.assert_called_once_with("Knowledge Packs")
    router = Mock()
    page = SimpleNamespace(window=lambda: SimpleNamespace(command_controller=router))
    AutomationPage.open_function(page, "knowledge_packs")
    router.reveal_group.assert_called_with(5, "Knowledge Packs")
    SetupPage.show_section(page, "support_diagnostics")
    router.reveal_group.assert_called_with(6, "Help")
