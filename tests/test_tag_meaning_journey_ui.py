"""Visible Tag Encyclopedia meaning edit, discard, and saved readback."""

from __future__ import annotations

import json
import hashlib
import os
import subprocess
import time
from pathlib import Path

from PySide6.QtCore import QPoint, Qt, QTimer
from PySide6.QtGui import QFont, QFontDatabase, QImage, QPainter
from PySide6.QtTest import QSignalSpy, QTest
from PySide6.QtWidgets import QDialogButtonBox, QPushButton


def _wait(predicate, scope, *, seconds=25):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        scope.settle(2)
        if predicate():
            return
        time.sleep(.005)
    assert predicate(), "Timed out waiting for the visible Tag journey"


def _click(button):
    assert button.isVisible() and button.isEnabled(), button.text()
    QTest.mouseClick(button, Qt.LeftButton)


def test_tag_meaning_discard_then_save_from_exact_search(monkeypatch, tmp_path, qt_test_scope):
    from core import TagDatabase
    from core.automation_rule_conversion import RulePairAdmission
    from core.app_state import AppState
    from core.settings import AppSettings
    from qt_app import knowledge_page, main_window
    from qt_app.main_window import TagManagerWindow

    monkeypatch.setenv("TAG_MANAGER_UI_TEST", "1")
    for module in (knowledge_page, main_window):
        for name, relative in (
            ("USER_DATA_DIR", "user"), ("CATEGORIES_PATH", "categories.json"),
            ("PATTERNS_PATH", "patterns.json"),
            ("RELATIONSHIPS_PATH", "user/relationships.json"),
            ("CONSUMER_POLICIES_PATH", "consumer_policies.json"),
        ):
            if hasattr(module, name):
                monkeypatch.setattr(module, name, tmp_path / relative)
    tag_path = tmp_path / "user" / "tags.json"
    tag_path.parent.mkdir()
    tags = TagDatabase(tag_path)
    tag = tags.add_known_tag("synthetic cobalt shimmer", category="image")
    tags.save()
    tags.rule_pair_admission = RulePairAdmission(tag_path.parent)
    original = tag_path.read_bytes()
    settings = AppSettings()
    settings.restore_last_dataset = False
    settings.check_dependencies_on_startup = False
    settings.check_updates_on_startup = False
    state = AppState(settings=settings, knowledge=tags)
    capture_root = os.environ.get("COLLECTIGEN_TAG_MEANING_CAPTURE_DIR")
    captures = []
    if capture_root:
        from qt_app.theme import apply_theme

        font_root = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
        for filename in ("segoeui.ttf", "segoeuib.ttf"):
            assert QFontDatabase.addApplicationFont(str(font_root / filename)) >= 0
        qt_test_scope.app.setFont(QFont("Segoe UI", 10))
        apply_theme(qt_test_scope.app, os.environ.get("COLLECTIGEN_TAG_MEANING_THEME", "dark"), False)
        output = Path(capture_root)
        output.mkdir(parents=True, exist_ok=True)

    window = qt_test_scope.show(TagManagerWindow(
        settings=settings, state=state, genuinely_new_profile=False,
    ))
    window.resize(1920, 1080)
    qt_test_scope.settle()

    def capture(name, dialog=None):
        if not capture_root:
            return
        import qt_visual_test as visual

        qt_test_scope.settle(3)
        canvas = QImage(1920, 1080, QImage.Format_ARGB32)
        canvas.fill(Qt.black)
        painter = QPainter(canvas)
        painter.drawPixmap(0, 0, window.grab())
        if dialog is not None:
            painter.drawPixmap(QPoint((1920 - dialog.width()) // 2,
                                      (1080 - dialog.height()) // 2), dialog.grab())
        painter.end()
        path = output / f"{len(captures) + 1:02d}_{name}.png"
        assert canvas.save(str(path))
        issues = visual.inspect(dialog or window)
        captures.append({"stage": name, "file": str(path),
                         "size": [1920, 1080], "issues": issues})

    item = next(window.navigation.item(index) for index in range(window.navigation.count())
                if window.navigation.item(index).text() == "Tag Encyclopedia")
    window.navigation.scrollToItem(item)
    QTest.mouseClick(window.navigation.viewport(), Qt.LeftButton,
                     pos=window.navigation.visualItemRect(item).center())
    _wait(lambda: hasattr(window, "knowledge_page"), qt_test_scope)
    page = window.knowledge_page
    _wait(lambda: page.knowledge_search.isVisible(), qt_test_scope)
    capture("start_search")

    phases = ["first_open"]
    errors = []
    first_modal_selection = []
    driver = qt_test_scope.own_timer(QTimer())
    driver.setInterval(20)

    def drive():
        try:
            dialog = page._active_tag_editor_dialog
            if dialog is None or not dialog.isVisible():
                return
            buttons = dialog.findChild(QDialogButtonBox)
            save = next(button for button in buttons.findChildren(QPushButton)
                        if button.text() == "Save Tag")
            if phases[0] == "first_open":
                first_modal_selection.append(page.category_workspace.membership_chips.selected_values())
                assert page.current_tag_id == tag.id
                assert page.tag_notes.toPlainText() == ""
                capture("opened_details", dialog)
                relationships = next(index for index in range(page.tag_editor_tabs.count())
                                     if page.tag_editor_tabs.tabText(index) == "Relationships")
                QTest.mouseClick(page.tag_editor_tabs.tabBar(), Qt.LeftButton,
                                 pos=page.tag_editor_tabs.tabBar().tabRect(relationships).center())
                assert page.tag_editor_tabs.currentIndex() == relationships
                assert [page.tag_relationship_tasks.tabText(index) for index in range(4)] == [
                    "Other Names", "Base && Composition", "Allowed Details", "Meaning Links",
                ]
                for title in ("Base && Composition", "Allowed Details", "Meaning Links"):
                    index = next(index for index in range(page.tag_relationship_tasks.count())
                                 if page.tag_relationship_tasks.tabText(index) == title)
                    QTest.mouseClick(page.tag_relationship_tasks, Qt.LeftButton,
                                     pos=page.tag_relationship_tasks.tabRect(index).center())
                    assert page.tag_relationship_tasks.currentIndex() == index
                    if title == "Allowed Details":
                        capture("allowed_details_task", dialog)
                page.tag_relationship_tasks.setFocus()
                QTest.keyClick(page.tag_relationship_tasks, Qt.Key_Left)
                assert page.tag_relationship_tasks.tabText(
                    page.tag_relationship_tasks.currentIndex()
                ) == "Allowed Details"
                basics = next(index for index in range(page.tag_editor_tabs.count())
                              if page.tag_editor_tabs.tabText(index) == "Basics")
                QTest.mouseClick(page.tag_editor_tabs.tabBar(), Qt.LeftButton,
                                 pos=page.tag_editor_tabs.tabBar().tabRect(basics).center())
                assert page.tag_editor_tabs.currentIndex() == basics
                page.tag_notes.setFocus()
                QTest.keyClicks(page.tag_notes, "A shimmering blue surface.")
                assert page.tag_notes.toPlainText() == "A shimmering blue surface."
                capture("draft_before_discard", dialog)
                discard = next(button for button in buttons.findChildren(QPushButton)
                               if button.text() == "Discard Tag Draft")
                phases[0] = "discarded"
                _click(discard)
            elif phases[0] == "discarded":
                assert page.current_tag_id == tag.id
                assert page.tag_notes.toPlainText() == ""
                assert tag_path.read_bytes() == original
                capture("discarded_same_tag", dialog)
                page.tag_notes.setFocus()
                QTest.keyClicks(page.tag_notes, "A reviewed shimmering blue surface.")
                relationships = next(index for index in range(page.tag_editor_tabs.count())
                                     if page.tag_editor_tabs.tabText(index) == "Relationships")
                QTest.mouseClick(page.tag_editor_tabs.tabBar(), Qt.LeftButton,
                                 pos=page.tag_editor_tabs.tabBar().tabRect(relationships).center())
                allowed = next(index for index in range(page.tag_relationship_tasks.count())
                               if page.tag_relationship_tasks.tabText(index) == "Allowed Details")
                QTest.mouseClick(page.tag_relationship_tasks, Qt.LeftButton,
                                 pos=page.tag_relationship_tasks.tabRect(allowed).center())

                def fail_policy(*_args, **_kwargs):
                    raise RuntimeError("synthetic policy write refused")

                monkeypatch.setattr(page._modifier_policy_service, "apply", fail_policy)
                editor = page.tag_allowed_modifier_editor
                editor.input.setCurrentIndex(editor.input.findData("modifier_color"))
                _click(editor.add_button)
                assert page._tag_save_pending
                assert page.tag_notes.toPlainText() == "A reviewed shimmering blue surface."
                assert "unsaved Tag draft remains available" in page.tag_save_status.text()
                assert page.tag_reuse_feedback.isVisible()
                assert "Allowed Details save not confirmed" in page.tag_reuse_feedback.text()
                assert "review the current policy before retrying" in page.tag_reuse_feedback.text()
                assert page._modifier_policy_service.rule_pair_admission == tags.rule_pair_admission
                capture("policy_failure_keeps_draft", dialog)
                editor.input.setCurrentIndex(editor.input.findData("modifier_color"))
                _click(editor.add_button)
                assert page._tag_save_pending
                assert editor.values() == ("modifier_color",)
                assert "Other Tag Details are still unsaved" in page.tag_save_status.text()
                assert "still unsaved" in page.tag_reuse_feedback.text()
                capture("policy_saved_separately", dialog)
                basics = next(index for index in range(page.tag_editor_tabs.count())
                              if page.tag_editor_tabs.tabText(index) == "Basics")
                QTest.mouseClick(page.tag_editor_tabs.tabBar(), Qt.LeftButton,
                                 pos=page.tag_editor_tabs.tabBar().tabRect(basics).center())
                assert page.tag_notes.toPlainText() == "A reviewed shimmering blue surface."
                capture("draft_before_save", dialog)
                phases[0] = "saving"
                _click(save)
            elif phases[0] == "saving" and page._tag_save_task is None:
                assert TagDatabase(tag_path).tags[tag.id].notes == "A reviewed shimmering blue surface."
                assert page.current_tag_id == tag.id
                capture("saved_details", dialog)
                page.tag_notes.setFocus()
                QTest.keyClick(page.tag_notes, Qt.Key_A, Qt.ControlModifier)
                QTest.keyClicks(page.tag_notes, "A later draft to discard.")
                capture("second_draft_before_discard", dialog)
                phases[0] = "discarding_second_draft"
                discard = next(button for button in buttons.findChildren(QPushButton)
                               if button.text() == "Discard Tag Draft")
                _click(discard)
            elif phases[0] == "discarding_second_draft":
                assert page.tag_notes.toPlainText() == "A reviewed shimmering blue surface."
                assert TagDatabase(tag_path).tags[tag.id].notes == "A reviewed shimmering blue surface."
                capture("saved_value_after_second_discard", dialog)
                phases[0] = "closing"
                _click(buttons.button(QDialogButtonBox.Close))
            elif phases[0] == "reopened":
                assert page.current_tag_id == tag.id
                assert page.tag_notes.toPlainText() == "A reviewed shimmering blue surface."
                assert page.tag_gallery.scroll.isHidden()
                assert page.tag_gallery.open_dataset.isHidden()
                capture("reopened_saved_readback", dialog)
                relationships = next(index for index in range(page.tag_editor_tabs.count())
                                     if page.tag_editor_tabs.tabText(index) == "Relationships")
                QTest.mouseClick(page.tag_editor_tabs.tabBar(), Qt.LeftButton,
                                 pos=page.tag_editor_tabs.tabBar().tabRect(relationships).center())
                allowed = next(index for index in range(page.tag_relationship_tasks.count())
                               if page.tag_relationship_tasks.tabText(index) == "Allowed Details")
                QTest.mouseClick(page.tag_relationship_tasks, Qt.LeftButton,
                                 pos=page.tag_relationship_tasks.tabRect(allowed).center())
                assert page.tag_allowed_modifier_editor.values() == ("modifier_color",)
                capture("reopened_policy_readback", dialog)
                phases[0] = "finished"
                _click(buttons.button(QDialogButtonBox.Close))
        except BaseException as exc:
            errors.append(f"{phases[0]}: {type(exc).__name__}: {exc}")
            driver.stop()
            dialog = page._active_tag_editor_dialog
            if dialog is not None:
                dialog.request_close = None
                dialog.reject()

    driver.timeout.connect(drive)
    try:
        assert page.category_workspace.initial_actions.isVisible()
        focus_requests = QSignalSpy(page.category_workspace.focus_global_search_requested)
        _click(page.category_workspace.find_tag_button)
        qt_test_scope.settle()
        assert focus_requests.count() == 1
        QTest.keyClicks(page.knowledge_search, tag.display)
        driver.start()
        QTest.keyClick(page.knowledge_search, Qt.Key_Return)
        driver.stop()
        assert not errors, "\n".join(errors)
        assert phases[0] == "closing"
        _wait(lambda: page.knowledge_search.isEnabled(), qt_test_scope)
        assert page.category_workspace.selected_key == ("category", tag.category)
        assert page.category_workspace.membership_chips.selected_values() == (tag.display,), (
            f"opened={first_modal_selection!r}; "
            f"refresh_ids={getattr(page, '_category_refresh_selection_ids', None)!r}; "
            f"selected={page.category_workspace.membership_chips.selected_values()!r}; "
            f"refresh_pending={page._category_refresh_pending!r}"
        )
        capture("returned_to_selected_tag")
        assert TagDatabase(tag_path).tags[tag.id].notes == "A reviewed shimmering blue surface."
        phases[0] = "reopened"
        assert page.knowledge_search.text() == tag.display
        assert not page.category_workspace.has_unsaved_changes()
        page.knowledge_search.setFocus()
        driver.start()
        QTest.keyClick(page.knowledge_search, Qt.Key_Return)
        driver.stop()
        assert not errors, "\n".join(errors)
        assert phases[0] == "finished"
        assert TagDatabase(tag_path).tags[tag.id].notes == "A reviewed shimmering blue surface."
        if capture_root:
            assert all(not capture_item["issues"] for capture_item in captures)
            from version import VERSION

            checkout = Path(__file__).resolve().parents[1]
            revision = subprocess.run(
                ["git", "rev-parse", "HEAD"], cwd=checkout,
                capture_output=True, text=True, check=True,
            ).stdout.strip()
            source = checkout / "qt_app" / "knowledge_page.py"
            gallery_source = checkout / "qt_app" / "gallery.py"
            (output / "report.json").write_text(json.dumps({
                "route": "Main window > Tag Encyclopedia > exact search Enter > Tag Details",
                "theme": os.environ.get("COLLECTIGEN_TAG_MEANING_THEME", "dark"),
                "font": "Segoe UI", "viewport": [1920, 1080],
                "app_version": VERSION, "git_revision": revision,
                "source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
                "gallery_sha256": hashlib.sha256(gallery_source.read_bytes()).hexdigest(),
                "relationship_sources": {
                    name: hashlib.sha256((checkout/name).read_bytes()).hexdigest()
                    for name in (
                        "core/tag_alias_relationships.py", "core/modifier_composition.py",
                        "core/relationship_workspace.py", "core/relationship_batch.py",
                        "core/tag_semantic_relationships.py", "core/allowed_dimension_policy.py",
                        "core/tag_record_save.py",
                    )
                },
                "runner_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                "captures": captures,
            }, indent=2), encoding="utf-8")
    finally:
        driver.stop()
        if getattr(page,"_active_tag_editor_dialog",None) is not None:
            page._active_tag_editor_dialog.request_close = None
            page._active_tag_editor_dialog.reject()
        window.close()
