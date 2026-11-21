"""Standalone G16 source checks; synthetic inputs, no suite/native/model imports."""
from copy import deepcopy
from pathlib import Path
from threading import Event
from types import SimpleNamespace as NS

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QDialog, QFileDialog, QMessageBox, QPushButton

from test_learning_focused_help_ui import library, capture, wait_for
from test_learning_guided_review_completion_ui import guided_source_font


class Reading(QDialog):
    def __init__(self, parent, marker="collectigenLearningLibraryOwner", callback=None):
        super().__init__(parent)
        self.setProperty(marker, True)
        self.refuse = True
        self.callback = callback
        self.show()

    def closeEvent(self, event):
        if self.refuse:
            event.ignore()
            return
        callback, self.callback = self.callback, None
        if callback is not None:callback()
        super().closeEvent(event)


@pytest.fixture
def owner(qt_test_scope, monkeypatch):
    from qt_app import organizer_prompt_dialog as module
    calls = []
    source = {"path": "synthetic-unread-image.png", "identity": {"image_sha256": "1" * 64},
        "analysis": {"schema_version": 1, "image_sha256": "1" * 64,
            "analysis_model_id": "synthetic-saved-knowledge", "parts": [
                {"id": "saved", "kind": "scene", "text": "Synthetic reviewed scene",
                    "origin": "reviewed_image_knowledge", "reviewed": True, "selected": False}]},
        "recorded_metadata": [{"positive_prompt": "Exact retained evidence", "unknown": {"keep": 7}}]}
    checkpoints = [{"label": "Synthetic checkpoint " + str(index), "resource_id": "sha256:" + str(index) * 64,
        "checkpoint_sha256": str(index) * 64, "registry_revision": "synthetic-revision"} for index in (2, 3)]
    def service(*args, **kwargs):
        calls.append((args, kwargs))
        return NS(proposals=[])
    d = module.OrganizerPromptDialog(source=source, checkpoints=checkpoints,
        settings=NS(synthetic=True), jobs=NS(jobs={}), suggestion_service=service,
        source_current_provider=lambda:deepcopy(source["identity"]),
        task_factory=lambda *a, **k:pytest.fail("No unrequested task construction"))
    qt_test_scope.show(d, size=(980, 760))
    finished = []
    d.finished.connect(finished.append)
    monkeypatch.setattr(module, "question_with_learning", lambda *a, **k:QMessageBox.Discard)
    yield NS(d=d, module=module, source=source, calls=calls, finished=finished, scope=qt_test_scope)
    for reader in d.findChildren(Reading):
        reader.refuse = False
        reader.callback = None
        reader.close()
    if d.isVisible():
        # Cleanup is not evidence of any completion route.
        QDialog.done(d, QDialog.Rejected)


def state(d):
    return (deepcopy(d.source), deepcopy(d.analysis), deepcopy(d._edits), d._key,
        d.positive.toPlainText(), d.negative.toPlainText(), d.review_text.toPlainText(),
        tuple(getattr(d, name).currentIndex() for name in ("checkpoint", "profile", "goal", "candidate")))


@pytest.mark.parametrize("name", ["checkpoint", "profile", "goal", "candidate"])
def test_combo_restores_original_before_reading_and_requires_explicit_retry(owner, name):
    d = owner.d
    if name == "candidate":
        d._add_candidate({"kind": "scene", "text": "Second synthetic text", "origin": "inferred",
            "reviewed": False, "selected": False})
    combo = getattr(d, name)
    previous = combo.currentIndex()
    target = 1 if previous != 1 else 0
    before = state(d)
    reader = Reading(d)
    combo.setCurrentIndex(target)
    assert state(d) == before and combo.currentIndex() == previous
    reader.refuse = False
    reader.close()
    assert state(d) == before
    combo.setCurrentIndex(target)
    assert combo.currentIndex() == target and not owner.calls


@pytest.mark.parametrize("change", ["source", "draft", "reentry", "new-reader"])
def test_settlement_change_holds_transfer_and_retains_authored_state(owner, change):
    d = owner.d
    d.positive.setPlainText("Original synthetic draft")
    QApplication.clipboard().setText("clipboard sentinel")
    def changed():
        if change == "source":d.source["identity"]["image_sha256"] = "4" * 64
        elif change == "draft":d.positive.setPlainText("Changed authored draft")
        elif change == "reentry":d._copy("positive")
        else:Reading(d)
    reader = Reading(d, callback=changed)
    reader.refuse = False
    d._copy("positive")
    assert QApplication.clipboard().text() == "clipboard sentinel"
    if change == "draft":assert d.positive.toPlainText() == "Changed authored draft"
    for item in d.findChildren(Reading):item.refuse = False;item.close()
    assert QApplication.clipboard().text() == "clipboard sentinel"
    d._copy("positive")
    assert QApplication.clipboard().text() == d.positive.toPlainText()


@pytest.mark.parametrize("route", ["use", "copy", "export", "analysis", "typing", "confirmation",
    "reject", "accept", "done", "close", "shutdown", "parent"])
@pytest.mark.parametrize("marker", ["collectigenLearningLibraryOwner", "collectigenLearningSearchOwner"])
def test_reading_refusal_precedes_original_effects(owner, monkeypatch, route, marker):
    d = owner.d
    d.positive.setPlainText("Retained synthetic draft")
    before = state(d)
    picker = []
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *a, **k:picker.append(True) or ("", ""))
    QApplication.clipboard().setText("clipboard sentinel")
    reader = Reading(d, marker)
    if route == "use":d._use_reviewed()
    elif route == "copy":d._copy("positive")
    elif route == "export":d._export()
    elif route == "analysis":d._analyze()
    elif route == "typing":QTest.keyClicks(d.positive, "blocked")
    elif route == "confirmation":assert not d.confirm_draft_loss()
    elif route == "done":d.done(77)
    elif route == "shutdown":assert not d.request_background_shutdown()
    elif route == "parent":assert not d.finish_parent_close()
    else:getattr(d, route)()
    assert state(d) == before and not d._closing and not owner.finished
    assert not owner.calls and not picker and QApplication.clipboard().text() == "clipboard sentinel"
    reader.refuse = False
    reader.close()
    assert state(d) == before and not owner.finished and not d._closing


def test_manual_review_per_target_copy_and_guarded_temporary_export(owner, tmp_path, monkeypatch):
    d = owner.d
    d.review_text.setPlainText("Deliberately edited synthetic scene")
    QTest.mouseClick(d.use_reviewed, Qt.LeftButton)
    assert d.positive.toPlainText() == "Deliberately edited synthetic scene"
    d.negative.setPlainText("Retained negative text")
    original = state(d)
    d.checkpoint.setCurrentIndex(1)
    d.profile.setCurrentIndex(1)
    d.positive.setPlainText("Other target draft")
    d.profile.setCurrentIndex(0)
    d.checkpoint.setCurrentIndex(0)
    assert d.positive.toPlainText() == original[4] and d.negative.toPlainText() == original[5]
    QTest.mouseClick(d.copy_positive, Qt.LeftButton)
    assert QApplication.clipboard().text() == original[4]
    target = tmp_path / "separate-prompt.txt"
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *a, **k:(str(target), "Text files (*.txt)"))
    QTest.mouseClick(d.export_text, Qt.LeftButton)
    assert original[4] in target.read_text(encoding="utf-8")
    assert original[5] in target.read_text(encoding="utf-8")
    saved = target.read_bytes()
    d.positive.setPlainText("A later authored draft")
    d._export()
    assert target.read_bytes() == saved and "Export unavailable" in d.status.text()
    assert d.source == original[0] and not owner.calls


def test_picker_reentry_retains_draft_without_writing(owner, tmp_path, monkeypatch):
    target = tmp_path / "must-not-exist.txt"
    def choose(*args):
        owner.d.positive.setPlainText("Changed while choosing destination")
        return str(target), "Text files (*.txt)"
    monkeypatch.setattr(QFileDialog, "getSaveFileName", choose)
    owner.d._export()
    assert not target.exists()
    assert owner.d.positive.toPlainText() == "Changed while choosing destination"


def test_existing_source_freshness_refusal_never_constructs_analysis(owner):
    owner.source["identity"]["image_sha256"] = "9" * 64
    owner.d._analyze()
    assert owner.d._task is None and not owner.calls
    assert "Source changed" in owner.d.status.text()


def test_original_suggestion_delivery_is_retained_but_does_not_replay_transfer(owner):
    d = owner.d
    d.positive.setPlainText("Original authored prompt")
    task = NS()
    d._task = task
    proposal = NS(kind="scene", text="Returned uncertain synthetic suggestion",
        source_label="Synthetic source", model_id="synthetic-model")
    reader = Reading(d, callback=lambda:d._complete(task, NS(proposals=[proposal])))
    reader.refuse = False
    QApplication.clipboard().setText("clipboard sentinel")
    d._copy("positive")
    assert d._task is None and len(d._candidates) == 2
    assert not d._candidates[-1]["reviewed"] and not d._candidates[-1]["selected"]
    assert d.positive.toPlainText() == "Original authored prompt"
    assert QApplication.clipboard().text() == "clipboard sentinel"
    d._copy("positive")
    assert QApplication.clipboard().text() == "Original authored prompt"


@pytest.mark.parametrize("route", ["button", "f1"])
def test_draft_loss_question_reading_declines_without_shutdown(owner, monkeypatch, route):
    from qt_app.dialog_lifetime import question_with_learning
    d = owner.d
    d.positive.setPlainText("Retained draft before confirmation reading")
    before = state(d)
    monkeypatch.setattr(owner.module, "question_with_learning", question_with_learning)
    def read_instead(prompt):
        owner.scope.show(prompt)
        if route == "button":
            button = next(b for b in prompt.buttons() if b.text().replace("&", "") == "Read Guide…")
            QTest.mouseClick(button, Qt.LeftButton)
        else:
            prompt.activateWindow();prompt.button(QMessageBox.Cancel).setFocus()
            QTest.keyClick(prompt.button(QMessageBox.Cancel), Qt.Key_F1)
        wait_for(lambda:d.help_button._help_dialog is not None and d.help_button._help_dialog.isVisible())
        assert not prompt.isVisible()
        return QDialog.Rejected
    monkeypatch.setattr(QMessageBox, "exec", read_instead)
    assert not d.confirm_draft_loss()
    assert state(d) == before and not d._closing and not owner.finished
    d.help_button._help_dialog.close()


def test_original_synthetic_worker_cancel_stays_open_until_explicit_retry(owner):
    from core.background_jobs import BackgroundJobManager
    from qt_app.workers import CoordinatedCallTask
    d = owner.d
    entered, release = Event(), Event()
    manager = BackgroundJobManager(limits={"gpu": 1})
    def service(*args, **kwargs):
        entered.set()
        assert release.wait(5)
        return NS(proposals=[])
    d.jobs, d.suggestion_service, d.task_factory = manager, service, CoordinatedCallTask
    try:
        d._analyze()
        wait_for(entered.is_set)
        task = d._task
        reader = Reading(d)
        d.reject()
        assert d._task is task and not task._cancelled and not owner.finished
        # Explicit Stop remains available despite refused instructional Close.
        QTest.mouseClick(d.cancel_analysis, Qt.LeftButton)
        assert task._cancelled and d._task is None
        reader.refuse = False;reader.close()
        d.reject()
        assert d.isVisible() and not owner.finished
        release.set()
        assert manager.shutdown(wait=True, timeout=5)
        owner.scope.settle(2)
        assert d.isVisible() and not owner.finished
        d.reject()
        assert owner.finished == [QDialog.Rejected]
    finally:
        release.set()
        assert manager.shutdown(wait=True, timeout=5)
    # A joined generated Python worker is not evidence about native host retirement.


@pytest.mark.parametrize("theme", ["light", "dark"])
def test_exact_f1_full_guide_find_note_failure_save_search_and_return(owner, library,
        guided_source_font, monkeypatch, theme):
    from qt_app.theme import apply_theme
    d = owner.d
    apply_theme(owner.scope.app, theme)
    d.positive.setPlainText("Retained synthetic prompt through reading")
    before = state(d)
    group = theme + "-organizer-prompt"
    capture(d, group, "01_standalone_prompt")
    d.activateWindow();d.help_button.setFocus();wait_for(d.help_button.hasFocus)
    QTest.keyClick(d.help_button, Qt.Key_F1)
    wait_for(lambda:d.help_button._help_dialog is not None)
    guide = d.help_button._help_dialog
    QTest.mouseClick(next(button for button in guide.findChildren(QPushButton)
        if button.accessibleName() == "Open offline Learning Library"), Qt.LeftButton)
    wait_for(lambda:library[1] and library[1][-1]._task is None and library[1][-1]._reader is not None)
    lib = library[1][-1]
    assert lib._context == "organizer-prompt-authoring"
    reader = lib._reader
    bar = reader.guide.verticalScrollBar()
    bar.setValue(bar.minimum())
    index = 0
    while True:
        capture(reader, group, "02_guide_" + str(index));index += 1
        if bar.value() == bar.maximum():break
        bar.setValue(min(bar.maximum(), bar.value() + max(1, bar.pageStep() - 24)))
        owner.scope.settle(2)
    QTest.keyClick(reader.guide, Qt.Key_F, Qt.ControlModifier)
    QTest.keyClicks(reader.find_text, "prompt")
    QTest.keyClick(reader.find_text, Qt.Key_Return)
    assert reader.guide.textCursor().hasSelection()
    capture(reader, group, "02b_article_find_match")
    reader.close();lib.notes_button.click()
    note = "Synthetic standalone prompt reading note"
    lib.note.setPlainText(note)
    monkeypatch.setattr(QMessageBox, "warning", lambda *a, **k:QMessageBox.Cancel)
    QApplication.clipboard().setText("clipboard sentinel")
    d._copy("positive")
    assert QApplication.clipboard().text() == "clipboard sentinel" and state(d) == before
    save = library[0].save_note
    def fail(*args, **kwargs):raise OSError("Synthetic note store unavailable")
    monkeypatch.setattr(library[0], "save_note", fail)
    lib.save_note_button.click();wait_for(lambda:lib._task is None)
    assert lib._note_dirty() and lib.note.toPlainText() == note
    d._copy("positive")
    assert QApplication.clipboard().text() == "clipboard sentinel"
    monkeypatch.setattr(library[0], "save_note", save)
    lib.save_note_button.click();wait_for(lambda:lib._task is None and not lib._note_dirty())
    assert library[0].note(lib._current.topic.topic_id) == note
    capture(lib, group, "03_saved_independent_note")
    lib.query.setText("prompt");lib.search_button.click();wait_for(lambda:lib._task is None)
    assert lib.results.count() >= 1
    lib.close();guide.close()
    assert state(d) == before and not owner.finished and not owner.calls
    d._copy("positive")
    assert QApplication.clipboard().text() == before[4]
    capture(d, group, "04_returned_draft")


def test_fresh_copy_clears_its_reading_notice_but_preserves_newer_service_notice(owner):
    o=owner;d=o.d
    reader=Reading(d)
    d._copy('positive')
    footer=d._window_status_footer
    assert 'Finish or save independent reading' in footer.details.toPlainText()
    reader.refuse=False;reader.close()
    d._copy('positive')
    assert 'Copied positive prompt' in d.status.text()
    assert footer.details.toPlainText()==''
    reader=Reading(d);d._copy('positive')
    footer.show_message('Original operation needs unrelated recovery')
    reader.refuse=False;reader.close();d._copy('positive')
    assert footer.details.toPlainText()=='Original operation needs unrelated recovery'
