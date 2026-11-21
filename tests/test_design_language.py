from __future__ import annotations

import ast
from pathlib import Path
import re
import pytest


def _app(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication

    return QApplication.instance() or QApplication([])


def test_status_action_panel_keeps_state_in_card_and_action_in_external_rail(monkeypatch):
    app=_app(monkeypatch)
    from PySide6.QtCore import Qt
    from qt_app.components import StatusActionPanel

    requested=[]
    panel=StatusActionPanel(
        "Library view","Ready","Continue from the saved view.",
        "Browse Saved Library",lambda:requested.append(True),primary=True,
    )
    panel.show(); app.processEvents()
    try:
        assert panel.card.objectName()=="statusActionCard"
        assert panel.action_panel.objectName()=="statusActionRail"
        assert panel.card.parent() is panel
        assert panel.action_panel.parent() is panel
        assert panel.action_button.parent() is panel.action_panel
        assert panel.status_label.alignment() & Qt.AlignRight
        assert bool(panel.action_button.property("primary"))
        panel.action_button.click()
        assert requested==[True]
    finally:
        panel.close(); app.processEvents()


def test_empty_state_panel_is_bounded_reusable_and_accessible(monkeypatch):
    app=_app(monkeypatch)
    from qt_app.components import EmptyStatePanel

    panel=EmptyStatePanel("Choose another filter.","No matching images")
    requested=[]
    action=panel.add_action("Choose Libraries…",lambda:requested.append(True))
    panel.show(); app.processEvents()
    try:
        assert panel.objectName()=="emptyStatePanel"
        assert panel.title_label.text()=="No matching images"
        assert panel.text()=="Choose another filter."
        assert panel.accessibleName()=="No matching images"
        panel.setText("Refresh the included libraries.")
        assert panel.text()=="Refresh the included libraries."
        assert panel.accessibleDescription()==panel.text()
        assert action.isVisible() and bool(action.property("primary"))
        action.click()
        assert requested==[True]
    finally:
        panel.close(); app.processEvents()


def test_empty_image_grid_uses_the_shared_empty_state_panel(monkeypatch):
    app=_app(monkeypatch)
    from qt_app.components import EmptyStatePanel
    from qt_app.gallery import ImageCardGrid

    grid=ImageCardGrid(); grid.show()
    grid.set_paths((),empty_text="No incoming images found.")
    app.processEvents()
    try:
        assert isinstance(grid._empty_widget,EmptyStatePanel)
        assert grid._empty_widget.text()=="No incoming images found."
        assert grid._empty_widget.minimumHeight()==240
    finally:
        grid.close(); app.processEvents()


def test_page_header_keeps_menu_help_without_a_duplicate_button(monkeypatch):
    app=_app(monkeypatch)
    from qt_app.components import ContextHelpButton,PageHeader

    header=PageHeader(
        "Dataset","3 images",
        "## Start here\n\nSelect an image to inspect it.",
    )
    header.add_action("Refresh",lambda:None)
    header.show(); app.processEvents()
    try:
        assert header.findChildren(ContextHelpButton)==[]

        dialog=header.show_help(); app.processEvents()
        assert dialog.isVisible()
        assert "Start here" in dialog.guide.toPlainText()
        assert "Select an image" in dialog.guide.toPlainText()
        assert header.show_help() is dialog
        dialog.close(); app.processEvents()
        reopened=header.show_help(); app.processEvents()
        assert reopened.isVisible()
        assert "Start here" in reopened.guide.toPlainText()
        reopened.close(); app.processEvents()
    finally:
        header.close(); app.processEvents()


def test_titleless_header_retains_context_actions_and_help(qt_test_scope):
    from PySide6.QtWidgets import QWidget,QVBoxLayout
    from qt_app.components import PageHeader
    owner=QWidget();layout=QVBoxLayout(owner)
    header=PageHeader("Dataset",help_text="Dataset guidance")
    layout.addWidget(header);layout.addStretch()
    qt_test_scope.show(owner,size=(700,300))
    previous_height=header.height()
    header.set_title_visible(False);qt_test_scope.settle()
    assert header.height()<=4 and header.height()<previous_height
    header.set_context("Selected: 2 images")
    action=header.add_action("Review",lambda:None)
    action.show();qt_test_scope.settle()
    assert header.subtitle.isVisible() and action.isVisible()
    assert header.height()>4 and header.title.isHidden()
    dialog=header.show_help();qt_test_scope.settle()
    assert dialog.windowTitle()=="Dataset Help"
    assert "Dataset guidance" in dialog.guide.toPlainText()
    dialog.close()


def test_help_menu_routes_to_each_workspace_and_retains_section_help(monkeypatch):
    monkeypatch.setenv("TAG_MANAGER_UI_TEST","1")
    app=_app(monkeypatch)
    from qt_app.components import ContextHelpButton,PageHeader
    from qt_app.main_window import TagManagerWindow

    window=TagManagerWindow()
    window.show(); app.processEvents()
    try:
        help_menu=next(action.menu() for action in window.menuBar().actions()
                       if action.text()=="Help")
        action=next(action for action in help_menu.actions()
                    if action.text()=="Help for Current Page")
        assert action.shortcut().toString()=="F1"
        assert any(action.text()=="Feedback…" for action in help_menu.actions())
        from qt_app.help_content import WORKSPACE_HELP, workspace_help
        topics={"Dashboard":"dashboard", "Ingest":"ingest", "Dataset":"dataset",
                "Review Center":"review", "Rules & Automation":"automation",
                "Tag Encyclopedia":"knowledge", "Setup":"setup", "Generate":"generate",
                "Training":"training"}
        seen=set()
        for index in range(window.stack.count()):
            window._ensure_page(index)
            window.stack.setCurrentIndex(index); app.processEvents()
            header=window.stack.currentWidget().findChild(PageHeader)
            assert header is not None and header.help_text
            topic=topics[header.title.text()]
            seen.add(topic)
            assert header.help_text.startswith(workspace_help(topic))
            assert header.findChildren(ContextHelpButton)==[]
            action.trigger(); app.processEvents()
            dialog=header._help_dialog
            assert dialog.isVisible()
            assert dialog.windowTitle()==f"{header.title.text()} Help"
            assert dialog.guide.toPlainText()
            dialog.close(); app.processEvents()

        assert seen==set(WORKSPACE_HELP)
        section=ContextHelpButton("Section","Section-specific guidance",window)
        section.show(); section.click(); app.processEvents()
        assert section._help_dialog.isVisible()
        assert section._help_dialog.guide.toPlainText()=="Section-specific guidance"
        section._help_dialog.close(); app.processEvents()
    finally:
        window.close(); app.processEvents()


@pytest.mark.parametrize("topic", ("models", "review-media", "generation-regions"))
def test_local_help_opens_with_f1_without_changing_dialog_state(topic, monkeypatch, tmp_path, qt_test_scope):
    from types import SimpleNamespace
    from PySide6.QtCore import QCoreApplication, QEvent, Qt
    from PySide6.QtTest import QTest
    from qt_app.help_content import section_help

    if topic == "models":
        from core.background_jobs import BackgroundJobManager
        from core.model_resource_registry import ModelResourceRegistry
        from qt_app.model_workspace_dialog import ModelWorkspaceDialog
        monkeypatch.setattr(ModelWorkspaceDialog, "_load", lambda self: None)
        dialog=ModelWorkspaceDialog(ModelResourceRegistry(tmp_path/"models.json"), BackgroundJobManager())
        dialog.search.setText("unsaved search")
        unchanged=lambda: dialog.search.text()=="unsaved search"
    elif topic == "review-media":
        from qt_app.media_library_dialog import MediaLibraryDialog
        monkeypatch.setattr(MediaLibraryDialog, "load_page", lambda self, *args: None)
        dialog=MediaLibraryDialog(SimpleNamespace(), [("Synthetic", tmp_path)])
        dialog.filter_combo.setCurrentText("Needs attention")
        unchanged=lambda: dialog.filter_combo.currentText()=="Needs attention"
    else:
        from qt_app.generation_regions_dialog import GenerationRegionsDialog
        dialog=GenerationRegionsDialog(None, global_prompt="Synthetic prompt", width=512, height=512)
        unchanged=lambda: dialog.accepted_spec is None and dialog.global_prompt=="Synthetic prompt"

    dialog.setWindowModality(Qt.ApplicationModal)
    qt_test_scope.show(dialog, size=(1100, 900))
    dialog.activateWindow(); dialog.help_button.setFocus(); qt_test_scope.settle()
    assert dialog.help_button.isVisible()
    QTest.keyClick(dialog.help_button, Qt.Key_F1)
    QTest.qWait(150)  # QPushButton shortcuts deliver clicked after animateClick's timer.
    qt_test_scope.settle()
    guide=dialog.help_button._help_dialog
    assert guide is not None and guide.isVisible()
    assert guide.guide.toPlainText() and dialog.help_button.help_text==section_help(topic)
    assert dialog.help_button.show_help() is guide
    assert unchanged()
    guide.close(); QCoreApplication.sendPostedEvents(guide, QEvent.DeferredDelete)
    qt_test_scope.settle()
    dialog.help_button.click(); qt_test_scope.settle()
    assert dialog.help_button._help_dialog.isVisible() and unchanged()
    dialog.help_button._help_dialog.close(); dialog.close()


def test_default_navigation_fits_page_names_and_narrow_widths_keep_tooltips(
    monkeypatch,
):
    monkeypatch.setenv("TAG_MANAGER_UI_TEST","1")
    app=_app(monkeypatch)
    from qt_app.main_window import TagManagerWindow

    window=TagManagerWindow()
    window.resize(1920,1040); window.show(); app.processEvents()
    try:
        longest=max(
            window.PAGE_NAMES,
            key=window.navigation.fontMetrics().horizontalAdvance,
        )
        required=window.navigation.fontMetrics().horizontalAdvance(longest)+80
        assert window.navigation.width()>=required
        assert tuple(
            window.navigation.item(index).toolTip()
            for index in range(window.navigation.count())
        )==tuple(window.PAGE_NAMES[index] for index in window.NAVIGATION_PAGE_ORDER)
    finally:
        window.close(); app.processEvents()


def test_navigation_modes_keep_every_section_identifiable_and_recoverable(
    monkeypatch,tmp_path,
):
    monkeypatch.setenv("TAG_MANAGER_UI_TEST","1")
    app=_app(monkeypatch)
    from PySide6.QtCore import QSettings,Qt
    from core import AppSettings
    import qt_app.main_window as main_window_module

    monkeypatch.setattr(main_window_module,"USER_DATA_DIR",tmp_path)
    legacy_settings=QSettings(str(tmp_path/"qt_ui.ini"),QSettings.IniFormat)
    legacy_settings.setValue("main/navigation_mode","hidden")
    legacy_settings.sync()
    window=main_window_module.TagManagerWindow(
        settings=AppSettings(),genuinely_new_profile=False,
    )
    assert window._navigation_mode=="compact"
    assert window.qt_settings.value("main/navigation_mode")=="compact"
    window.navigation.setCurrentRow(2)
    try:
        window.set_navigation_mode("compact")
        app.processEvents()
        assert window.navigation.currentRow()==2
        assert window.navigation_panel.width()<=58
        assert window.navigation.width()<=50
        assert not window.navigation.isHidden()
        assert bool(window.navigation.property("compactNavigation"))
        assert window.navigation_mode_button.menu() is None
        assert window.navigation_mode_button.isCheckable()
        assert window.navigation_mode_button.isChecked()
        assert "View" not in [action.text() for action in window.menuBar().actions()]
        assert all(
            not window.navigation.item(index).text()
            and window.navigation.item(index).toolTip()==window.PAGE_NAMES[window.NAVIGATION_PAGE_ORDER[index]]
            and window.navigation.item(index).data(Qt.AccessibleTextRole)==window.PAGE_NAMES[window.NAVIGATION_PAGE_ORDER[index]]
            and not window.navigation.item(index).icon().isNull()
            for index in range(window.navigation.count())
        )

        window.set_navigation_mode("hidden")
        app.processEvents()
        assert window._navigation_mode=="compact"
        assert window.qt_settings.value("main/navigation_mode")=="compact"
        assert not window.navigation.isHidden()

        window.navigation_mode_button.click()
        assert window._navigation_mode=="expanded"
        assert not window.navigation_mode_button.isChecked()
        from PySide6.QtTest import QTest
        QTest.keyClick(window.navigation_mode_button,Qt.Key_Space)
        assert window._navigation_mode=="compact"
        assert window.navigation_mode_button.isChecked()
        assert window.navigation.currentRow()==2

        window.set_navigation_mode("expanded")
        app.processEvents()
        assert not window.navigation.isHidden()
        assert not bool(window.navigation.property("compactNavigation"))
        assert tuple(
            window.navigation.item(index).text()
            for index in range(window.navigation.count())
        )==tuple(window.PAGE_NAMES[index] for index in window.NAVIGATION_PAGE_ORDER)
        assert window.qt_settings.value("main/navigation_mode")=="expanded"
        window.set_navigation_mode("compact")
    finally:
        window.close(); app.processEvents()

    restored=main_window_module.TagManagerWindow(
        settings=AppSettings(),genuinely_new_profile=False,
    )
    try:
        assert restored._navigation_mode=="compact"
        assert not restored.navigation.isHidden()
        assert all(
            not restored.navigation.item(index).text()
            for index in range(restored.navigation.count())
        )
    finally:
        restored.close(); app.processEvents()


def test_comfortable_theme_uses_roomy_routine_controls(monkeypatch):
    app=_app(monkeypatch)
    from PySide6.QtWidgets import QLineEdit,QPushButton
    from qt_app.components import compact_button
    from qt_app.theme import build_stylesheet

    previous=app.styleSheet(); app.setStyleSheet(build_stylesheet("light"))
    button=QPushButton("Save Changes")
    compact=compact_button(QPushButton("Help"))
    field=QLineEdit()
    try:
        assert button.sizeHint().height()>=34
        assert compact.sizeHint().height()>=28
        assert field.sizeHint().height()>=34
        assert compact.sizeHint().height()<button.sizeHint().height()
    finally:
        button.close(); compact.close(); field.close()
        app.setStyleSheet(previous); app.processEvents()


def test_primary_ui_copy_avoids_known_generated_sounding_phrases():
    root=Path(__file__).resolve().parents[1]/"qt_app"
    source="\n".join(
        path.read_text(encoding="utf-8")
        for path in sorted(root.glob("*.py"))
    )
    awkward_phrases=(
        "Build / Refresh Index",
        "Cancel Waiting",
        "Competing work: ",
        "Dismiss Visible Noise",
        "Exact before, after, and downstream boundary",
        "Keep or create",
        "Record Unchecked as Reviewed Exclusions",
        "Retry Selected",
        "Use in Matching SDXL Tag",
    )
    assert [phrase for phrase in awkward_phrases if phrase in source]==[]


def test_static_primary_labels_do_not_use_programmer_plural_notation():
    root=Path(__file__).resolve().parents[1]/"qt_app"
    constructors={"QCheckBox","QGroupBox","QLabel","QPushButton","QRadioButton"}
    findings=[]
    for path in sorted(root.glob("*.py")):
        tree=ast.parse(path.read_text(encoding="utf-8"),filename=str(path))
        for node in ast.walk(tree):
            if not isinstance(node,ast.Call) or not node.args:
                continue
            name=(
                node.func.id if isinstance(node.func,ast.Name) else
                node.func.attr if isinstance(node.func,ast.Attribute) else ""
            )
            if name not in constructors:
                continue
            values=[
                child.value for child in ast.walk(node.args[0])
                if isinstance(child,ast.Constant) and isinstance(child.value,str)
            ]
            if any("(s)" in value for value in values):
                findings.append(f"{path.name}:{node.lineno}")
    assert findings==[]


def test_unreleased_patch_notes_use_plain_product_language():
    root=Path(__file__).resolve().parents[1]
    changelog=(root/"CHANGELOG.md").read_text(encoding="utf-8")
    unreleased=changelog.split("## Unreleased",1)[1].split("\n## ",1)[0]
    internal_phrases=(
        "acceptance criteria",
        "authority boundary",
        "canonical repository",
        "checkpoint gate",
        "deterministic planner",
    )
    assert [value for value in internal_phrases if value in unreleased.casefold()]==[]
    assert "(s)" not in unreleased
    assert re.search(r"\b[A-Z]{2,}-\d+\b",unreleased) is None

    bullets=[
        block.strip() for block in re.split(r"\n(?=- )",unreleased.strip())
        if block.strip()
    ]
    assert all(block.startswith("- ") for block in bullets)
    assert all(len(block)<=500 for block in bullets)


def test_ux01_workflow_layout_matrix_covers_every_workspace_and_review_dimension():
    root=Path(__file__).resolve().parents[1]
    matrix=(root/"docs"/"UX01_WORKFLOW_LAYOUT_MATRIX.md").read_text(
        encoding="utf-8",
    )

    from qt_app.main_window import TagManagerWindow

    for page_name in TagManagerWindow.PAGE_NAMES:
        assert f"| **{page_name}** |" in matrix

    required_dimensions=(
        "Navigation and return context",
        "Primary-action hierarchy",
        "Command ownership",
        "Default disclosure",
        "Selection and state handoff",
        "Parenting and modality",
        "Focus and keyboard exit",
        "Density, scrolling, splitters, and paging",
        "Empty, loading, error, and recovery placement",
        "Compact versus full workflows",
    )
    assert [value for value in required_dimensions if value not in matrix]==[]
    assert "## Not yet completed by this handoff" in matrix
    assert "not evidence that `QA-02`" in matrix
