"""Visible Category Workspace removal entry and canonical saved outcomes.

This covers the ordinary single-zone route, not large-batch continuation.
"""
from types import SimpleNamespace
from pathlib import Path
import json
import os
import time

import pytest
from PySide6.QtCore import Qt, QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QMenu

from core import ImageRecord, TagDatabase
from core.history_workflow import HistoryCaptureOperation
from test_category_workspace import _workspace
from test_history_workflow import capture_rig
from test_image_tag_removal import _image


@pytest.mark.parametrize("cancel_review,fail_retirement", [(True, ""), (False, ""), (False, "before"), (False, "after"), (False, "reload")])
def test_visible_category_removal_entry_preserves_cancel_or_saves_completion(
    monkeypatch, tmp_path, capture_rig, qt_test_scope, cancel_review, fail_retirement,
):
    from qt_app import category_workspace as module
    from qt_app.image_tag_removal_dialog import ImageTagRemovalDialog

    categories, tags, patterns = _workspace(tmp_path)
    target, other = tags.find("blue eyes"), tags.find("black hair")
    for image in capture_rig.images:
        _image(image.parent, image.name, tags, target, other)
    before = {image: image.with_suffix(".tags.json").read_bytes()
              for image in capture_rig.images}
    tag_before = tags.path.read_bytes()
    monkeypatch.setattr(module, "USER_DATA_DIR", tmp_path / "isolated-user")
    rows = [SimpleNamespace(path=str(image), tags=[target.display, other.display],
            tag_sources={target.display: ["Confirmed Image Knowledge"]},
            sidecar_exists=True) for image in capture_rig.images]
    index = SimpleNamespace(all_records=lambda: rows, put=lambda *a, **k: None)
    operations = []

    def capture(images):
        operation = HistoryCaptureOperation(capture_rig.configuration, images,
            operation_kind="image_tag_removal")
        operations.append(operation)
        return operation

    workspace = qt_test_scope.show(module.CategoryWorkspace(
        tags, categories, patterns, image_index_provider=lambda: index,
        history_operation_factory=capture,
    ))
    workspace.resize(1600, 900)
    if fail_retirement:
        native_save = workspace.session.save
        def refuse_retirement(**kwargs):
            if fail_retirement == "after":
                native_save(**kwargs)
            raise OSError("Synthetic reusable Tag storage unavailable")
        monkeypatch.setattr(workspace.session, "save", refuse_retirement)
        if fail_retirement == "reload":
            def refuse_reload():
                raise OSError("Synthetic saved Tag authority could not be read")
            monkeypatch.setattr(tags, "load", refuse_reload)
    capture_root = os.environ.get("COLLECTIGEN_REMOVAL_ENTRY_CAPTURES")
    views = []
    if capture_root:
        from PySide6.QtGui import QFont, QFontDatabase
        from qt_app.theme import apply_theme
        for filename in ("segoeui.ttf", "segoeuib.ttf"):
            assert QFontDatabase.addApplicationFont("C:/Windows/Fonts/" + filename) >= 0
        qt_test_scope.app.setFont(QFont("Segoe UI", 10))
        apply_theme(qt_test_scope.app, os.environ.get("COLLECTIGEN_REMOVAL_ENTRY_THEME", "dark"), False)
        output = Path(capture_root) / ("cancel" if cancel_review else "retirement_failed_"+fail_retirement if fail_retirement else "complete")
        output.mkdir(parents=True, exist_ok=False)
        workspace.resize(1760, 960)

    def snapshot(stage, widget):
        if not capture_root:
            return
        import qt_visual_test as visual
        qt_test_scope.settle(2)
        path = output / f"{stage}.png"
        assert widget.grab().save(str(path))
        views.append({"stage": stage, "file": str(path),
            "size": [widget.width(), widget.height()], "issues": visual.inspect(widget)})

    def wait(predicate):
        deadline = time.monotonic() + 15
        while not predicate() and time.monotonic() < deadline:
            qt_test_scope.settle(2)
            time.sleep(.005)
        assert predicate(), ("Visible removal route did not reach its expected state",
            QApplication.activeModalWidget(),
            QApplication.activePopupWidget())

    # Search, browse and select through the actual controls, not private handlers.
    QTest.keyClicks(workspace.search, "Eyes")
    wait(lambda: any(workspace.structure_tree.topLevelItem(i).childCount()
                    for i in range(workspace.structure_tree.topLevelItemCount())))
    tree = workspace.structure_tree
    pending = [tree.topLevelItem(i) for i in range(tree.topLevelItemCount())]
    selected = None
    while pending:
        item = pending.pop()
        if item.data(0, Qt.UserRole) == ("category", "eyes"):
            selected = item
            break
        pending.extend(item.child(i) for i in range(item.childCount()))
    assert selected is not None
    tree.scrollToItem(selected)
    QTest.mouseClick(tree.viewport(), Qt.LeftButton,
                     pos=tree.visualItemRect(selected).center())
    wait(lambda: workspace.membership_chips.isVisible()
         and bool(workspace.membership_chips._chips))
    chip = next(chip for chip in workspace.membership_chips._chips
                if chip.value == target.display)
    QTest.mouseClick(chip, Qt.LeftButton)
    assert workspace.membership_chips.selected_values() == (target.display,)
    snapshot("selected_tag", workspace)

    phases, errors = [], []
    timer = qt_test_scope.own_timer(QTimer())
    timer.setInterval(20)

    def drive():
        try:
            popup = QApplication.activePopupWidget()
            if isinstance(popup, QMenu) and "menu" not in phases:
                action = next(action for action in popup.actions()
                    if action.text().startswith("Remove 1 Selected Tag from System Knowledge"))
                assert action.isEnabled()
                assert "confirmed image facts" in action.toolTip()
                phases.append("menu")
                position = popup.actionGeometry(action).center()
                QTimer.singleShot(0, lambda: QTest.mouseClick(popup, Qt.LeftButton, pos=position))
                return
            modal = QApplication.activeModalWidget()
            if isinstance(modal, module.QMessageBox) and "warning" not in phases:
                assert modal.windowTitle() == "Confirmed image facts still use this Tag"
                assert modal.text() == "Review 3 affected images before removing 1 reusable Tag."
                assert "Confirmed uses: 3\nOlder image records to check: 0" in modal.informativeText()
                snapshot("scope_warning", modal)
                phases.append("warning")
                button = next(button for button in modal.buttons()
                    if button.text().startswith("Review Affected Images"))
                QTimer.singleShot(0, lambda: QTest.mouseClick(button, Qt.LeftButton))
                return
            if isinstance(modal, ImageTagRemovalDialog) and "review" not in phases:
                if modal.preview is None or modal._task is not None:
                    return
                assert modal.preview.ready and len(modal.preview.items) == 3
                assert [label.text() for label in modal.count_values] == ["3", "3", "0", "0"]
                snapshot("image_review", modal)
                phases.append("review")
                QTest.mouseClick(modal.cancel_button if cancel_review else modal.remove_button,
                                 Qt.LeftButton)
        except Exception as error:
            errors.append(error)
            timer.stop()
            modal = QApplication.activeModalWidget()
            if modal is not None:
                modal.reject()
            popup = QApplication.activePopupWidget()
            if popup is not None:
                popup.close()

    timer.timeout.connect(drive)
    timer.start()
    try:
        QTest.mouseClick(workspace.actions_button, Qt.LeftButton)
        try:
            wait(lambda: bool(errors) or ("review" in phases
                 and not workspace.has_active_tag_removal()
                 and workspace._automatic_save_task is None))
        except AssertionError as error:
            raise AssertionError(f"Removal entry phases: {phases}; errors: {errors}") from error
        if errors:
            raise errors[0]
        assert phases == ["menu", "warning", "review"]
        assert not workspace.has_unsaved_changes()
        if cancel_review:
            assert tags.path.read_bytes() == tag_before
            assert not operations
            for image in capture_rig.images:
                assert image.with_suffix(".tags.json").read_bytes() == before[image]
        else:
            assert len(operations) == 1
            assert (target.id in tags.tags) == (fail_retirement in {"before", "reload"})
            assert (target.id in TagDatabase(tags.path).tags) == (fail_retirement in {"before", "reload"})
            if fail_retirement:
                assert "Image corrections to 3 images remain saved" in workspace.status.text()
                if fail_retirement == "before":
                    assert tags.path.read_bytes() == tag_before
                    assert "Reusable Tags remain available in reloaded Knowledge" in workspace.status.text()
                elif fail_retirement == "after":
                    assert "Reusable Tags are absent from reloaded Knowledge" in workspace.status.text()
                    assert "Review the saved result before repeating removal" in workspace.status.text()
                else:
                    assert "outcome is unverified" in workspace.status.text()
            else:
                assert "Saved image corrections: 3" in workspace.status.text()
                assert "affect reusable Tags only, not image facts" in workspace.status.text()
                assert "Image data was not rewritten" not in workspace.status.text()
            for image in capture_rig.images:
                assert ImageRecord(image).annotation.all_structured_tags() == [other.display]
                assert image.with_suffix(".txt").read_text() == "blue eyes, smile"
                context = operations[0].context_for(image)
                assert context.store.current_head(context.entity) is not None
        snapshot("cancelled_return" if cancel_review else "retirement_failed" if fail_retirement else "saved_result", workspace)
        if capture_root:
            from tools.test_evidence import build_test_evidence
            from version import VERSION
            report = dict(build_test_evidence(Path(__file__).resolve().parents[1], VERSION, Path(__file__)),
                views=views, status="passed" if not any(view["issues"] for view in views) else "needs_layout_review")
            (output / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
            assert report["status"] == "passed", views
    finally:
        timer.stop()
        workspace.request_tag_removal_shutdown()
        wait(lambda: not workspace.has_active_tag_removal()
             and workspace._automatic_save_task is None)
        workspace.close()
