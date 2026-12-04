"""Isolated component routes for instructional content; no normal profiles/libraries."""
from dataclasses import replace
from datetime import date
import json
import os
from pathlib import Path
import re
import socket
from threading import Event, get_ident
from time import monotonic, sleep

import pytest
import qt_visual_test as visual
from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QFont, QFontDatabase, QTextDocument
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QComboBox, QDialogButtonBox, QFileDialog, QMessageBox, QPlainTextEdit, QPushButton
from shiboken6 import isValid

from core.learning_library import LearningLibrary, export_pack, parse_cohort


def wait_for(predicate, timeout=8):
    deadline = monotonic() + timeout
    while not predicate() and monotonic() < deadline:
        QTest.qWait(10)
    assert predicate()


def capture_optional(widget, group, name):
    root = os.environ.get("COLLECTIGEN_LEARNING_LIBRARY_CAPTURE_DIR")
    if not root:
        return
    target = Path(root) / group / f"{name}.png"
    target.parent.mkdir(parents=True, exist_ok=True)
    assert not target.exists(), "Retain prior captures; choose a new run directory"
    original = visual.OUTPUT
    try:
        visual.OUTPUT = target.parent
        report = visual.capture(QApplication.instance(), widget, name, widget.width(), widget.height())
    finally:
        visual.OUTPUT = original
    with (target.parent/'geometry.jsonl').open('a',encoding='utf-8') as output:
        output.write(json.dumps(report)+'\n')
    assert not report['issues'], report['issues']


def apply_test_theme(app, theme, scale=1):
    """Explicit text stress; no claim of native display/DPI qualification."""
    from qt_app.theme import apply_theme
    apply_theme(app, theme, False)
    if scale != 1:
        app.setStyleSheet(re.sub(r"(\d+(?:\.\d+)?)pt", lambda m: f"{float(m[1]) * scale:g}pt", app.styleSheet()))


def make_cohort(identity="synthetic-guidance", revision="1", *, prefix="synthetic", extra=None):
    topics = []
    for slug, title, body, kind, context in (
        ("metadata", "Review Metadata", "## Start\n\nPreserve original Metadata.\n\n## Recover\n\nReview before retry.", "concept", "dataset"),
        ("captions", "Choose training captions", "## Captions\n\nSelect confirmed facts for training captions.", "walkthrough", "training"),
    ):
        topics.append(dict(topic_id=f"{prefix}:{slug}", revision=revision, title=title,
            body=body, kind=kind, source="synthetic:source", license="synthetic-test-only",
            author="Synthetic author", reviewer="Synthetic reviewer", as_of="2026-01-01",
            synonyms=["sidecar" if slug == "metadata" else "caption"], tags=[slug],
            applicability=[["Synthetic tool", revision]], contexts=[context],
            links=[f"{prefix}:captions" if slug == "metadata" else f"{prefix}:metadata"],
            review_state="review-needed"))
    if extra:
        topics[0].update(extra)
    return parse_cohort(json.dumps(dict(schema_version=1, cohort_id=identity,
        revision=revision, as_of="2026-01-01", license="synthetic-test-only", topics=topics)).encode())


@pytest.fixture
def library(tmp_path):
    return LearningLibrary(tmp_path / "explicit-synthetic-reading-state", make_cohort())


@pytest.fixture(autouse=True)
def discard_only_at_test_teardown(monkeypatch, qt_test_scope):
    monkeypatch.setattr(QMessageBox, "warning", lambda *a, **k: QMessageBox.Discard)
    font_id = QFontDatabase.addApplicationFont("C:/Windows/Fonts/segoeui.ttf")
    assert font_id >= 0
    qt_test_scope.app.setFont(QFont(QFontDatabase.applicationFontFamilies(font_id)[0], 10))
    yield
    assert QFontDatabase.removeApplicationFont(font_id)


def show_library(scope, library, **kwargs):
    from qt_app.learning_library_dialog import LearningLibraryDialog
    dialog = scope.show(LearningLibraryDialog(library=library, **kwargs), size=(960, 680))
    wait_for(lambda: dialog._task is None and "topics shown" in dialog.status.text())
    return dialog


def choose_first(dialog):
    dialog.results.setFocus()
    QTest.keyClick(dialog.results, Qt.Key_Home)
    wait_for(lambda: dialog._task is None and dialog.open_button.isEnabled())


def click_review(dialog, text):
    review = dialog._review
    assert review and review.isVisible()
    button = next(b for b in review.findChildren(QPushButton) if b.text() == text)
    QTest.mouseClick(button, Qt.LeftButton)


@pytest.mark.parametrize(("theme", "font_scale"), [(theme, scale) for theme in ("dark", "light") for scale in (1, 1.5)])
def test_library_read_filter_related_bookmark_history_note_and_offline_captures(qt_test_scope, library, monkeypatch, theme, font_scale):
    from qt_app.theme import apply_theme
    monkeypatch.setattr(socket, "socket", lambda *a, **k: pytest.fail("No network"))
    app = qt_test_scope.app
    font_id = QFontDatabase.addApplicationFont("C:/Windows/Fonts/segoeui.ttf")
    assert font_id >= 0
    def capture(widget, name):
        capture_optional(widget, f"{theme}-font-{font_scale}", name)
    try:
        app.setFont(QFont(QFontDatabase.applicationFontFamilies(font_id)[0], round(10 * font_scale)))
        apply_test_theme(app, theme, font_scale)
        dialog = show_library(qt_test_scope, library)
        dialog.resize(960, 680)
        QTest.qWait(40)
        assert dialog.query.font().pointSizeF() == pytest.approx(10 * font_scale)
        assert dialog.source.text() == 'Select a topic to inspect its source and review details.'
        assert dialog.height() <= 720 and dialog.width() <= 1280
        capture(dialog, "01_library_start")
        choose_first(dialog)
        assert "review needed" in dialog.source.text()
        assert "Earlier source date" in dialog.source.text()
        assert "##" not in dialog.preview.toPlainText()
        QTest.mouseClick(dialog.open_button, Qt.LeftButton)
        wait_for(lambda: dialog._reader is not None and dialog._reader.isVisible())
        reader = dialog._reader
        assert "Preserve original Metadata" in reader.guide.toPlainText()
        reader.topics.setFocus()
        QTest.keyClick(reader.topics, Qt.Key_End)
        assert reader.guide.textCursor().block().text() == "Recover"
        QTest.keyClicks(reader.find_text, "review")
        assert reader.find_next.isEnabled()
        capture(reader, "02_safe_reader")
        QTest.mouseClick(reader.follow, Qt.LeftButton)
        wait_for(lambda: dialog._reader is not reader and dialog._task is None)
        assert "training captions" in dialog._reader.guide.toPlainText()
        QTest.mouseClick(dialog._reader.findChild(QDialogButtonBox).button(QDialogButtonBox.Close), Qt.LeftButton)
        dialog.activateWindow()
        QTest.mouseClick(dialog.back_button, Qt.LeftButton)
        wait_for(lambda: dialog._task is None)
        assert dialog._current.topic.topic_id == "synthetic:metadata"
        dialog._reader.close()
        QTest.mouseClick(dialog.bookmark_button, Qt.LeftButton)
        wait_for(lambda: dialog._task is None)
        assert library.bookmarks() == (("synthetic:metadata", "1"),)
        QTest.mouseClick(dialog.notes_button, Qt.LeftButton)
        QTest.keyClicks(dialog.note, "Keep my comparison")
        QTest.mouseClick(dialog.save_note_button, Qt.LeftButton)
        wait_for(lambda: dialog._task is None)
        assert library.note("synthetic:metadata") == "Keep my comparison"
        assert dialog.height() <= 720
        capture(dialog, "03_saved_note")
        QTest.mouseClick(dialog.details_button, Qt.LeftButton)
        assert dialog.guide_details.isVisible() and not dialog.note.isVisible()
        assert dialog.height() <= 720
        capture(dialog, "04_source_details")
        dialog.reading_view.setCurrentIndex(dialog.reading_view.findData("bookmarks"))
        wait_for(lambda: dialog._task is None)
        assert dialog.results.count() == 1, (dialog.status.text(), dialog.query.text(), dialog.scope.currentData(), dialog.kind.currentData(), dialog._bookmarks)
        dialog.reading_view.setCurrentIndex(dialog.reading_view.findData("history"))
        wait_for(lambda: dialog._task is None)
        assert dialog.results.count() == 2
        QTest.keyClicks(dialog.query, "unmatchedword")
        QTest.keyClick(dialog.query, Qt.Key_Return)
        wait_for(lambda: dialog._task is None)
        assert dialog.results.count() == 0 and "No topics match" in dialog.status.text()
        capture(dialog, "05_no_results")
        dialog.close()
    finally:
        assert QFontDatabase.removeApplicationFont(font_id)


def test_dirty_note_survives_filters_failed_save_and_stale_reload(qt_test_scope, library, monkeypatch):
    library.save_note("synthetic:metadata", "saved before opening")
    dialog = show_library(qt_test_scope, library)
    choose_first(dialog)
    assert dialog.note.toPlainText() == "saved before opening"
    dialog.note.setPlainText("my unsaved change")
    dialog.scope.setCurrentIndex(dialog.scope.findData("captions"))
    QTest.mouseClick(dialog.search_button, Qt.LeftButton)
    wait_for(lambda: dialog._task is None)
    assert dialog.results.count() == 1
    dialog.scope.setCurrentIndex(0)
    QTest.mouseClick(dialog.search_button, Qt.LeftButton)
    wait_for(lambda: dialog._task is None)
    choose_first(dialog)
    assert dialog.note.toPlainText() == "my unsaved change"
    library.save_note("synthetic:metadata", "other window saved", expected="saved before opening")
    QTest.mouseClick(dialog.save_note_button, Qt.LeftButton)
    wait_for(lambda: dialog._task is None)
    assert "Note changed" in dialog.status.text()
    assert dialog.note.toPlainText() == "my unsaved change"
    assert library.note("synthetic:metadata") == "other window saved"
    QTest.mouseClick(dialog.reload_note_button, Qt.LeftButton)
    wait_for(lambda: dialog._task is None and dialog._review is not None)
    assert "my unsaved change" in dialog._review.findChild(QPlainTextEdit).toPlainText()
    click_review(dialog, "Use Saved Note")
    assert dialog.note.toPlainText() == "other window saved"
    dialog.close()


def test_context_filters_are_exact_and_unsupported_mapping_can_browse(qt_test_scope, library):
    dialog = show_library(qt_test_scope, library, context="dataset")
    assert dialog.results.count() == 1
    QTest.mouseClick(dialog.context_button, Qt.LeftButton)
    wait_for(lambda: dialog._task is None)
    assert dialog.results.count() == 2
    dialog.close()
    other = show_library(qt_test_scope, library, context="invented-widget")
    assert not other.context_button.isEnabled() and other.results.count() == 2
    other.close()


def test_untrusted_markdown_cannot_load_resources_or_follow_external_links(qt_test_scope, library, monkeypatch):
    from qt_app.learning_library_dialog import LearningTopicReader, SafeTopicBrowser
    article = library.articles()[0]
    article = replace(article, topic=replace(article.topic, title='<img src="file:///do-not-read.png">',
        body='## Safe\n\n![remote](https://invalid.example/image.png)\n![file](file:///do-not-read.png)\n[external](https://invalid.example)'))
    loads = []
    original = SafeTopicBrowser.loadResource
    def guarded(self, kind, url):
        loads.append(url.toString())
        return original(self, kind, url)
    monkeypatch.setattr(SafeTopicBrowser, "loadResource", guarded)
    monkeypatch.setattr(socket, "socket", lambda *a, **k: pytest.fail("No network"))
    reader = qt_test_scope.show(LearningTopicReader(article, [], None), size=(640, 520))
    assert isinstance(reader.guide, SafeTopicBrowser)
    assert not reader.guide.openLinks() and not reader.guide.openExternalLinks()
    assert reader.guide.loadResource(QTextDocument.ImageResource, QUrl("file:///do-not-read.png")).isEmpty()
    requests = []
    reader.topic_requested.connect(requests.append)
    reader.guide.anchorClicked.emit(QUrl("https://invalid.example"))
    assert requests == []
    reader.guide.anchorClicked.emit(QUrl("learning:metadata"))
    assert requests == ["learning:metadata"]
    reader.close()


@pytest.mark.parametrize("theme", ["dark", "light"])
def test_pack_import_export_recovery_reviews_and_state_preservation(qt_test_scope, library, tmp_path, monkeypatch, theme):
    from PySide6.QtWidgets import QPlainTextEdit
    from qt_app.theme import apply_theme
    qt_test_scope.app.setFont(QFont("Segoe UI", 10))
    apply_test_theme(qt_test_scope.app, theme)
    imported = make_cohort("extra-guidance", prefix="extra")
    chosen = tmp_path / "chosen.zip"
    chosen.write_bytes(export_pack(imported))
    destination = tmp_path / "transfer.zip"
    destination.write_bytes(b"previous file")
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *a, **k: (str(chosen), ""))
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *a, **k: (str(destination), ""))
    dialog = show_library(qt_test_scope, library)
    choose_first(dialog)
    dialog.note.setPlainText("private draft must survive")
    QTest.mouseClick(dialog.packs_button, Qt.LeftButton)
    chooser = next(b for b in dialog._packs.findChildren(QPushButton) if b.text() == "Choose Pack to Review…")
    QTest.mouseClick(chooser, Qt.LeftButton)
    wait_for(lambda: dialog._task is None and dialog._review is not None)
    assert "Publisher identity and review claims are unverified" in dialog._review.findChild(QPlainTextEdit).toPlainText()
    capture_optional(dialog._review, f"packs-{theme}", "01_import_review")
    assert len(library.cohorts()) == 1
    click_review(dialog, "Import Reviewed Pack")
    wait_for(lambda: dialog._task is None and len(library.cohorts()) == 2)
    assert 'Learning Pack imported' in dialog.status.text()
    assert dialog._drafts["synthetic:metadata"] == "private draft must survive"
    capture_optional(dialog, f"packs-{theme}", "02_imported_topics")
    QTest.mouseClick(dialog.packs_button, Qt.LeftButton)
    dialog.pack_cohort.setCurrentIndex(dialog.pack_cohort.findData("extra-guidance"))
    export_button = next(b for b in dialog._packs.findChildren(QPushButton) if b.text() == "Export Chosen Cohort…")
    QTest.mouseClick(export_button, Qt.LeftButton)
    wait_for(lambda: dialog._task is None and dialog._review.isVisible())
    assert "Replace existing file" in dialog._review.findChild(QPlainTextEdit).toPlainText()
    capture_optional(dialog._review, f"packs-{theme}", "03_export_review")
    click_review(dialog, "Export Reviewed File")
    wait_for(lambda: dialog._task is None)
    from core.learning_library import inspect_pack
    exported = inspect_pack(destination.read_bytes())
    assert exported.raw == imported.raw and b"private draft" not in exported.raw
    backup = list(tmp_path.glob("transfer.zip.*.previous"))[0]
    assert backup.read_bytes() == b"previous file"
    assert str(backup) in dialog.pack_status.toPlainText()
    dialog._packs.activateWindow()
    dialog.pack_status.setFocus()
    QTest.qWait(50)
    QTest.keyClick(dialog.pack_status, Qt.Key_End, Qt.ControlModifier)
    assert dialog.pack_status.textCursor().atEnd()
    capture_optional(dialog._packs, f"packs-{theme}", "04_export_completion")
    recover = next(b for b in dialog._packs.findChildren(QPushButton) if b.text() == "Review Previous Revision…")
    QTest.mouseClick(recover, Qt.LeftButton)
    wait_for(lambda: dialog._task is None and dialog._review.isVisible())
    assert "Deactivate this first import" in dialog._review.findChild(QPlainTextEdit).toPlainText()
    capture_optional(dialog._review, f"packs-{theme}", "05_recovery_review")
    click_review(dialog, "Restore Reviewed Activation")
    wait_for(lambda: dialog._task is None and len(library.cohorts()) == 1)
    assert 'activation restored' in dialog.status.text()
    assert dialog._drafts["synthetic:metadata"] == "private draft must survive"
    monkeypatch.setattr(QMessageBox, "warning", lambda *a, **k: QMessageBox.Discard)
    dialog.close()


def test_delayed_note_save_disables_new_edits_and_close_drains_exact_write(qt_test_scope, library, monkeypatch):
    entered, release = Event(), Event()
    original = library.save_note
    threads = []
    def delayed(*args, **kwargs):
        threads.append(get_ident())
        entered.set()
        release.wait(5)
        return original(*args, **kwargs)
    monkeypatch.setattr(library, "save_note", delayed)
    dialog = show_library(qt_test_scope, library)
    choose_first(dialog)
    QTest.mouseClick(dialog.notes_button, Qt.LeftButton)
    QTest.keyClicks(dialog.note, "reviewed text")
    QTest.mouseClick(dialog.save_note_button, Qt.LeftButton)
    wait_for(entered.is_set)
    assert "Saving private note" in dialog.activity_scope.text()
    assert "Elapsed" in dialog.activity_scope.text() and "Total not yet known" in dialog.activity_scope.text()
    assert dialog.activity.isVisible() and not dialog.cancel_button.isEnabled()
    assert not dialog.note.isEnabled()
    assert dialog.note.toPlainText() == "reviewed text"
    monkeypatch.setattr(QMessageBox, "warning", lambda *a, **k: QMessageBox.Discard)
    dialog.close()
    assert isValid(dialog) and dialog.isVisible() and dialog._task is not None
    release.set()
    wait_for(lambda: not isValid(dialog) or not dialog.isVisible())
    assert threads != [get_ident()]
    assert library.note("synthetic:metadata") == "reviewed text"


def test_large_subject_list_is_bounded_and_omitted_exact_tag_is_reachable(qt_test_scope, tmp_path):
    raw = json.loads(make_cohort().raw)
    template = raw["topics"][0]
    raw["topics"] = [dict(template, topic_id=f"synthetic:topic-{index}", tags=[f"subject-{index}"])
                     for index in range(140)]
    library = LearningLibrary(tmp_path / "synthetic-large-subjects", parse_cohort(json.dumps(raw).encode()))
    dialog = show_library(qt_test_scope, library)
    assert dialog.scope.count() == 129 and dialog.results.count() == 100
    assert "First 128 subjects" in dialog.status.text()
    assert dialog.scope.findData("subject-139") == -1
    dialog.scope.setFocus()
    dialog.scope.lineEdit().selectAll()
    QTest.keyClicks(dialog.scope.lineEdit(), "subject-139")
    QTest.mouseClick(dialog.search_button, Qt.LeftButton)
    wait_for(lambda: dialog._task is None)
    assert dialog.results.count() == 1
    assert dialog.results.item(0).data(Qt.UserRole)[0].topic.topic_id == "synthetic:topic-139"
    dialog.close()


@pytest.mark.parametrize(("theme", "font_scale"), [(theme, scale) for theme in ("dark", "light") for scale in (1, 1.5)])
def test_delayed_search_stop_failure_retry_and_close_wait_for_physical_return(qt_test_scope, library, monkeypatch, theme, font_scale):
    import qt_app.learning_library_dialog as ui
    from qt_app.theme import apply_theme
    qt_test_scope.app.setFont(QFont("Segoe UI", round(10 * font_scale)))
    apply_test_theme(qt_test_scope.app, theme, font_scale)
    group = f"delayed-{theme}-font-{font_scale}"
    dialog = show_library(qt_test_scope, library)
    entered, release = Event(), Event()
    original = ui.LearningTopicIndex
    calls = []
    class DelayedIndex(original):
        def search(self, *args, **kwargs):
            calls.append(get_ident())
            entered.set()
            release.wait(5)
            return super().search(*args, **kwargs)
    monkeypatch.setattr(ui, "LearningTopicIndex", DelayedIndex)
    QTest.keyClicks(dialog.query, "Metadata")
    QTest.mouseClick(dialog.search_button, Qt.LeftButton)
    wait_for(entered.is_set)
    QTest.qWait(80)
    assert dialog.activity.isVisible() and "Finding local topics" in dialog.activity_scope.text()
    assert dialog.height() <= 720
    capture_optional(dialog, group, "01_search_wait")
    QTest.mouseClick(dialog.cancel_button, Qt.LeftButton)
    assert dialog._task is not None
    release.set()
    wait_for(lambda: dialog._task is None)
    assert dialog.results.count() == 0 and "Stopped" in dialog.status.text()
    capture_optional(dialog, group, "02_stopped")
    class FailedIndex(original):
        def search(self, *args, **kwargs):
            raise ValueError("synthetic damaged index refusal")
    monkeypatch.setattr(ui, "LearningTopicIndex", FailedIndex)
    QTest.mouseClick(dialog.search_button, Qt.LeftButton)
    wait_for(lambda: dialog._task is None)
    assert "synthetic damaged index refusal" in dialog.status.text()
    capture_optional(dialog, group, "03_failure")
    monkeypatch.setattr(ui, "LearningTopicIndex", original)
    QTest.mouseClick(dialog.search_button, Qt.LeftButton)
    wait_for(lambda: dialog._task is None)
    assert dialog.results.count() == 1
    capture_optional(dialog, group, "04_retry_result")
    entered.clear(); release.clear()
    monkeypatch.setattr(ui, "LearningTopicIndex", DelayedIndex)
    QTest.mouseClick(dialog.search_button, Qt.LeftButton)
    wait_for(entered.is_set)
    dialog.close()
    assert isValid(dialog) and dialog.isVisible()
    assert "Finishing before Close" in dialog.activity_scope.text()
    capture_optional(dialog, group, "05_close_drain")
    release.set()
    wait_for(lambda: not isValid(dialog) or not dialog.isVisible())
    assert all(thread != get_ident() for thread in calls)


def test_stale_import_and_export_refuse_and_dirty_close_can_be_cancelled(qt_test_scope, library, tmp_path, monkeypatch):
    chosen = tmp_path / "incoming.zip"
    chosen.write_bytes(export_pack(make_cohort("pack-one", prefix="one")))
    destination = tmp_path / "outgoing.zip"
    destination.write_bytes(b"old destination")
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *a, **k: (str(chosen), ""))
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *a, **k: (str(destination), ""))
    dialog = show_library(qt_test_scope, library)
    choose_first(dialog)
    dialog.note.setPlainText("still unsaved")
    QTest.mouseClick(dialog.packs_button, Qt.LeftButton)
    button = next(b for b in dialog._packs.findChildren(QPushButton) if b.text() == "Choose Pack to Review…")
    QTest.mouseClick(button, Qt.LeftButton)
    wait_for(lambda: dialog._task is None and dialog._review is not None)
    library.import_reviewed(library.preview_import(export_pack(make_cohort("other-pack", prefix="other"))))
    click_review(dialog, "Import Reviewed Pack")
    wait_for(lambda: dialog._task is None)
    assert "Library changed" in dialog.status.text()
    assert {c.cohort_id for c in library.cohorts()} == {"synthetic-guidance", "other-pack"}
    assert dialog.note.toPlainText() == "still unsaved"
    button = next(b for b in dialog._packs.findChildren(QPushButton) if b.text() == "Export Chosen Cohort…")
    QTest.mouseClick(button, Qt.LeftButton)
    wait_for(lambda: dialog._task is None and dialog._review.isVisible())
    destination.write_bytes(b"newer file")
    click_review(dialog, "Export Reviewed File")
    wait_for(lambda: dialog._task is None)
    assert "destination changed" in dialog.status.text()
    assert destination.read_bytes() == b"newer file"
    assert dialog.note.toPlainText() == "still unsaved"
    dialog._packs.close()
    monkeypatch.setattr(QMessageBox, "warning", lambda *a, **k: QMessageBox.Cancel)
    dialog.close()
    assert dialog.isVisible() and dialog.note.toPlainText() == "still unsaved"
    monkeypatch.setattr(QMessageBox, "warning", lambda *a, **k: QMessageBox.Discard)
    dialog.close()


def test_failed_mutable_save_refuses_pending_close_and_preserves_draft(qt_test_scope, library, monkeypatch):
    entered, release = Event(), Event()
    def failed(*args, **kwargs):
        entered.set()
        release.wait(5)
        raise OSError("synthetic storage unavailable")
    monkeypatch.setattr(library, "save_note", failed)
    dialog = show_library(qt_test_scope, library)
    choose_first(dialog)
    dialog.note.setPlainText("preserve after failure")
    QTest.mouseClick(dialog.save_note_button, Qt.LeftButton)
    wait_for(entered.is_set)
    dialog.close()
    assert dialog._closing and dialog.isVisible()
    release.set()
    wait_for(lambda: dialog._task is None)
    assert not dialog._closing and dialog.isVisible()
    assert dialog.note.toPlainText() == "preserve after failure"
    assert "synthetic storage unavailable" in dialog.status.text()
    assert dialog.save_note_button.isEnabled()
    dialog.close()


def test_related_topic_with_multiple_revisions_requires_explicit_choice(qt_test_scope, tmp_path):
    raw = json.loads(make_cohort().raw)
    raw["topics"].append(dict(raw["topics"][0], revision="2", body="## Changed\n\nDifferent revision guidance."))
    library = LearningLibrary(tmp_path / "synthetic-revisions", parse_cohort(json.dumps(raw).encode()))
    dialog = show_library(qt_test_scope, library)
    choose_first(dialog)
    assert "Multiple revisions" in dialog.source.text()
    QTest.mouseClick(dialog.open_button, Qt.LeftButton)
    wait_for(lambda: dialog._reader is not None and dialog._task is None)
    first = dialog._reader
    QTest.mouseClick(first.follow, Qt.LeftButton)
    wait_for(lambda: dialog._reader is not first and dialog._task is None)
    second = dialog._reader
    QTest.mouseClick(second.follow, Qt.LeftButton)
    wait_for(lambda: dialog._review is not None and dialog._review.isVisible())
    assert dialog._reader is second
    choices = next(c for c in dialog._review.findChildren(QComboBox) if c.accessibleName() == "Exact learning topic revision")
    choices.setCurrentIndex(1)
    click_review(dialog, "Read Chosen Revision")
    wait_for(lambda: dialog._reader is not second and dialog._task is None)
    assert "Different revision guidance" in dialog._reader.guide.toPlainText()
    assert dialog._current.topic.revision == "2"
    assert "Multiple revisions" in dialog.source.text()
    dialog.close()


def test_failed_initial_load_has_explicit_retry_without_default_profile(qt_test_scope, library, tmp_path, monkeypatch):
    import qt_app.learning_library_dialog as ui
    calls = []
    chosen_root = tmp_path / "explicit-retry-root"
    def load(state_dir):
        assert state_dir == chosen_root
        calls.append(get_ident())
        if len(calls) == 1:
            raise OSError("synthetic first read unavailable")
        return library
    monkeypatch.setattr(ui, "open_bundled_library", load)
    dialog = qt_test_scope.show(ui.LearningLibraryDialog(state_dir=chosen_root), size=(960, 680))
    wait_for(lambda: dialog._task is None)
    assert "synthetic first read unavailable" in dialog.status.text()
    assert dialog.search_button.text() == "Retry Loading"
    QTest.mouseClick(dialog.search_button, Qt.LeftButton)
    wait_for(lambda: dialog._task is None and dialog.results.count() == 2)
    assert dialog.search_button.text() == "Find Topics"
    assert len(calls) == 2 and all(thread != get_ident() for thread in calls)
    dialog.close()


@pytest.mark.parametrize('theme', ['dark', 'light'])
@pytest.mark.parametrize('state', ['deprecated', 'unsupported'])
def test_unknown_source_date_and_qualified_guidance_are_visible(qt_test_scope, tmp_path, state, theme):
    apply_test_theme(qt_test_scope.app, theme)
    library = LearningLibrary(tmp_path/'qualified', make_cohort(extra={
        'as_of':'0001-01-01', 'review_state':state}))
    dialog = show_library(qt_test_scope, library)
    choose_first(dialog)
    assert state in dialog.source.text()
    assert 'Source date not recorded' in dialog.source.text() and '0001' not in dialog.source.text()
    QTest.mouseClick(dialog.details_button, Qt.LeftButton)
    assert 'As of: not recorded' in dialog.guide_details.toPlainText()
    assert "(('" not in dialog.guide_details.toPlainText()
    QTest.mouseClick(dialog.open_button, Qt.LeftButton)
    wait_for(lambda: dialog._task is None and dialog._reader is not None)
    reader = dialog._reader
    assert state in reader.evidence_status.text() and 'not recorded' in reader.evidence_status.text()
    assert '0001' not in reader.evidence_status.text()
    capture_optional(reader, f'qualification-{theme}-{state}', '01_qualified_reader')
    returns = [button for button in reader.findChildren(QPushButton)
               if button.isVisible() and button.accessibleName() == 'Return to Learning Library']
    assert len(returns) == 1
    assert not any(button.isVisible() for button in reader.findChildren(QPushButton)
                   if button.accessibleName() == 'Open offline Learning Library')
    QTest.mouseClick(returns[0], Qt.LeftButton)
    wait_for(lambda: not isValid(reader) or not reader.isVisible())
    assert dialog.isVisible()
    dialog.close()


def test_update_that_removes_a_topic_refuses_until_its_pending_note_is_saved(qt_test_scope, library, tmp_path, monkeypatch):
    community = make_cohort('community', prefix='community')
    library.import_reviewed(library.preview_import(export_pack(community)))
    dialog = show_library(qt_test_scope, library)
    item = next(dialog.results.item(i) for i in range(dialog.results.count())
                if dialog.results.item(i).data(Qt.UserRole)[0].topic.topic_id == 'community:metadata')
    QTest.mouseClick(dialog.results.viewport(), Qt.LeftButton, pos=dialog.results.visualItemRect(item).center())
    wait_for(lambda: dialog._task is None and dialog._current.topic.topic_id == 'community:metadata')
    QTest.mouseClick(dialog.notes_button, Qt.LeftButton)
    QTest.keyClicks(dialog.note, 'Keep this pending comparison')
    changed = json.loads(community.raw)
    changed['revision'] = '2'
    changed['topics'] = [t for t in changed['topics'] if t['topic_id'] != 'community:metadata']
    path = tmp_path/'removed-topic.zip'
    path.write_bytes(export_pack(parse_cohort(json.dumps(changed).encode())))
    monkeypatch.setattr(QFileDialog, 'getOpenFileName', lambda *args, **kwargs: (str(path), ''))
    def review_import():
        QTest.mouseClick(dialog.packs_button, Qt.LeftButton)
        button = next(b for b in dialog._packs.findChildren(QPushButton) if b.text() == 'Choose Pack to Review…')
        QTest.mouseClick(button, Qt.LeftButton)
        wait_for(lambda: dialog._task is None and dialog._review is not None and dialog._review.isVisible())
        click_review(dialog, 'Import Reviewed Pack')
    review_import()
    assert 'Save the pending notes' in dialog.status.text() and library.generation == 1
    assert dialog.note.toPlainText() == 'Keep this pending comparison'
    assert library.find('community:metadata', '1') is not None
    QTest.mouseClick(dialog.save_note_button, Qt.LeftButton)
    wait_for(lambda: dialog._task is None)
    review_import()
    wait_for(lambda: dialog._task is None and library.generation == 2)
    assert library.find('community:metadata', '1') is None
    assert library.note('community:metadata') == 'Keep this pending comparison'
    dialog.close()


def test_40000_topic_library_load_and_exact_search_keep_widgets_bounded(qt_test_scope, tmp_path, monkeypatch):
    import qt_app.learning_library_dialog as ui
    raw = json.loads(make_cohort().raw)
    template = raw['topics'][0]
    raw['topics'] = [dict(template, topic_id=f'synthetic:topic-{index}', title=f'Topic {index}',
        body='Synthetic Metadata guidance.' + (' lastneedle' if index == 39999 else ''),
        tags=[f'subject-{index}']) for index in range(40000)]
    payload = json.dumps(raw).encode()
    timings = []
    started = monotonic()
    def load(state_dir):
        content = parse_cohort(payload)
        timings.append(('parsed', monotonic() - started))
        library = LearningLibrary(state_dir, content)
        timings.append(('state_ready', monotonic() - started))
        return library
    monkeypatch.setattr(ui, 'open_bundled_library', load)
    dialog = qt_test_scope.show(ui.LearningLibraryDialog(state_dir=tmp_path/'scale-state'), size=(960,680))
    def background_wait(predicate):
        # Cooperatively release Python's GIL while this CPU-bound worker runs;
        # retain the original 40-second bound and actual Qt event delivery.
        deadline = monotonic() + 40
        while not predicate() and monotonic() < deadline:
            qt_test_scope.app.processEvents()
            sleep(0.005)
        assert predicate(), (dialog.status.text(), dialog.activity_scope.text(), timings)
    try:
        background_wait(lambda: dialog._task is None and dialog.results.count() == 100)
        assert len(dialog._articles) == 40000 and dialog.scope.count() == 129
        QTest.keyClicks(dialog.query, 'lastneedle')
        QTest.mouseClick(dialog.search_button, Qt.LeftButton)
        background_wait(lambda: dialog._task is None and dialog.results.count() == 1)
        assert dialog.results.item(0).data(Qt.UserRole)[0].topic.topic_id == 'synthetic:topic-39999'
        print('Scale worker timings:', timings, 'total', monotonic() - started)
    finally:
        if isValid(dialog):
            dialog.close()
            background_wait(lambda: not isValid(dialog) or dialog._task is None)


def test_stop_during_disposable_index_build_checks_the_original_cancellation(qt_test_scope, library, monkeypatch):
    import qt_app.learning_library_dialog as ui
    dialog = show_library(qt_test_scope, library)
    original = ui.LearningTopicIndex
    entered, release, built = Event(), Event(), Event()
    class HeldBuild(original):
        def __init__(self, *args, **kwargs):
            entered.set()
            assert release.wait(10)
            super().__init__(*args, **kwargs)
            built.set()
    monkeypatch.setattr(ui, 'LearningTopicIndex', HeldBuild)
    try:
        QTest.keyClicks(dialog.query, 'Metadata')
        QTest.mouseClick(dialog.search_button, Qt.LeftButton)
        wait_for(entered.is_set)
        QTest.mouseClick(dialog.cancel_button, Qt.LeftButton)
        assert dialog._task is not None
        release.set()
        wait_for(lambda: dialog._task is None)
        assert not built.is_set() and not dialog.results.count()
        assert 'Stopped' in dialog.status.text()
    finally:
        release.set()
        wait_for(lambda: dialog._task is None)


def test_long_article_heading_and_keyboard_reading_fit_the_font_stress_view(qt_test_scope, tmp_path):
    apply_test_theme(qt_test_scope.app, 'dark', 1.5)
    body = '\n\n'.join(f'## Section {number}\n\nRead this synthetic explanation.' for number in range(800))
    library = LearningLibrary(tmp_path/'long-reading', make_cohort(extra={
        'title': 'A deliberately long instructional title ' * 6,
        'body': body}))
    dialog = show_library(qt_test_scope, library)
    choose_first(dialog)
    QTest.mouseClick(dialog.open_button, Qt.LeftButton)
    wait_for(lambda: dialog._task is None and dialog._reader is not None)
    reader = dialog._reader
    assert reader.width() <= 1280 and reader.height() <= 720
    assert reader.title_text.toPlainText() == 'A deliberately long instructional title ' * 6
    reader.activateWindow()
    reader.title_text.setFocus()
    QTest.qWait(50)
    QTest.keyClick(reader.title_text, Qt.Key_End, Qt.ControlModifier)
    assert reader.title_text.textCursor().atEnd()
    assert reader.title_text.verticalScrollBar().value() > 0
    reader.topics.setFocus()
    QTest.keyClick(reader.topics, Qt.Key_End)
    assert reader.guide.textCursor().block().text() == 'Section 799'
    capture_optional(reader, 'long-reading-font-1.5', '01_long_article')
    dialog.close()


def test_exported_shipped_content_import_is_explicitly_reviewed_as_no_change(qt_test_scope, library, tmp_path, monkeypatch):
    destination = tmp_path/'shipped-transfer.zip'
    monkeypatch.setattr(QFileDialog, 'getSaveFileName', lambda *a, **k: (str(destination), ''))
    monkeypatch.setattr(QFileDialog, 'getOpenFileName', lambda *a, **k: (str(destination), ''))
    dialog = show_library(qt_test_scope, library)
    QTest.mouseClick(dialog.packs_button, Qt.LeftButton)
    export = next(b for b in dialog._packs.findChildren(QPushButton) if b.text() == 'Export Chosen Cohort…')
    QTest.mouseClick(export, Qt.LeftButton)
    wait_for(lambda: dialog._task is None and dialog._review is not None and dialog._review.isVisible())
    click_review(dialog, 'Export Reviewed File')
    wait_for(lambda: dialog._task is None and destination.is_file())
    choose = next(b for b in dialog._packs.findChildren(QPushButton) if b.text() == 'Choose Pack to Review…')
    QTest.mouseClick(choose, Qt.LeftButton)
    wait_for(lambda: dialog._task is None and dialog._review.isVisible())
    assert 'already installed' in dialog._review.findChild(QPlainTextEdit).toPlainText()
    click_review(dialog, 'Import Reviewed Pack')
    wait_for(lambda: dialog._task is None)
    assert library.generation == 0 and len(library.cohorts()) == 1
    assert 'no content changed' in dialog.status.text()
    dialog.close()


@pytest.mark.parametrize('theme', ['dark', 'light'])
def test_library_own_help_button_and_f1_keep_private_draft(qt_test_scope, tmp_path, theme):
    from core.learning_library import bundled_cohort
    library = LearningLibrary(tmp_path/'explicit-own-help', bundled_cohort())
    apply_test_theme(qt_test_scope.app, theme)
    dialog = show_library(qt_test_scope, library)
    choose_first(dialog)
    QTest.mouseClick(dialog.notes_button, Qt.LeftButton)
    QTest.keyClicks(dialog.note, 'Keep private draft')
    identity = dialog._note_identity
    QTest.mouseClick(dialog.library_help_button, Qt.LeftButton)
    wait_for(lambda: dialog._task is None and dialog._reader is not None and dialog._reader.isVisible())
    assert dialog._current.topic.topic_id == 'learning:library'
    assert 'Save Note' in dialog._reader.guide.toPlainText()
    capture_optional(dialog._reader, f'own-help-{theme}', '01_using_library')
    first_reader = dialog._reader
    first_reader.activateWindow()
    first_reader.guide.setFocus()
    QTest.qWait(50)
    QTest.keyClick(first_reader.guide, Qt.Key_F1)
    wait_for(lambda: dialog._task is None and dialog._reader is not first_reader
             and isValid(dialog._reader) and dialog._reader.isVisible())
    assert dialog._current.topic.topic_id == 'learning:library'
    assert dialog._drafts[identity] == 'Keep private draft' and library.note(identity) == ''
    dialog._reader.close()
    dialog.activateWindow()
    dialog.query.setFocus()
    QTest.qWait(50)
    QTest.keyClick(dialog.query, Qt.Key_F1)
    wait_for(lambda: dialog._task is None and dialog._reader is not None
             and isValid(dialog._reader) and dialog._reader.isVisible())
    assert dialog._current.topic.topic_id == 'learning:library'
    dialog.close()
