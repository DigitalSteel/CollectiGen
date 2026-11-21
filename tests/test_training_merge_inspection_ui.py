"""Original Training source entry and generated Merge files; no Root/Reader."""
import os
from pathlib import Path
from threading import Event, get_ident
from time import monotonic
from types import SimpleNamespace

import pytest
from PySide6.QtCore import QCoreApplication, QSettings, Qt, QTimer, QUrl
from PySide6.QtGui import QFont, QFontDatabase
from PySide6.QtTest import QTest
from PySide6.QtWidgets import (QApplication, QDialog, QDialogButtonBox, QFileDialog,
    QLineEdit, QPushButton, QVBoxLayout)

from core.background_jobs import BackgroundJobManager
from test_training_experiments_merge import adapter_file
from test_training_page import Catalog, Controller


def wait(scope, predicate):
    deadline = monotonic() + 10
    while not predicate() and monotonic() < deadline:
        scope.settle(2)
        QTest.qWait(10)
    assert predicate()


def capture(widget, theme, name):
    root = os.environ.get("MERGE_EVIDENCE_DIR")
    if not root: return
    path = Path(root) / "captures" / theme / (name + ".png")
    path.parent.mkdir(parents=True, exist_ok=True)
    assert not path.exists()
    QTest.qWait(50)  # Observe a settled Qt layout, not the pre-layout click frame.
    assert widget.width() <= 1920 and widget.height() <= 1080
    assert widget.grab().save(str(path))


@pytest.fixture
def entry(qt_test_scope, monkeypatch, tmp_path):
    # Original page and original connector; only unrelated catalog/controller
    # factories are synthetic. No normal shell/profile/runtime is constructed.
    from core import training_workspace as catalog_module
    from qt_app import training_workflow_controller, training_workspace
    from qt_app.modal_feedback import FeedbackEnabledDialog
    jobs = BackgroundJobManager()
    font = QFontDatabase.addApplicationFont("C:/Windows/Fonts/segoeui.ttf")
    assert font >= 0
    qt_test_scope.app.setFont(QFont(QFontDatabase.applicationFontFamilies(font)[0], 10))
    monkeypatch.setattr(catalog_module, "TrainingWorkspace", lambda **_: Catalog())
    monkeypatch.setattr(training_workflow_controller, "shared_training_workflow", lambda *_: Controller())
    shell = FeedbackEnabledDialog()
    shell.state = SimpleNamespace(jobs=jobs)
    page = training_workspace.create_training_page(shell)
    shell.training_page = page
    QVBoxLayout(shell).addWidget(page)
    qt_test_scope.show(shell, size=(1500, 920))
    wait(qt_test_scope, lambda: page._loaded and page._task is None)
    # Chooser history/settings are generated, never the normal desktop profile.
    old = (QSettings.defaultFormat(), QCoreApplication.organizationName(), QCoreApplication.applicationName())
    QSettings.setDefaultFormat(QSettings.IniFormat)
    QSettings.setPath(QSettings.IniFormat, QSettings.UserScope, str(tmp_path / "qt-settings"))
    QCoreApplication.setOrganizationName("CollectiGenGeneratedQA")
    QCoreApplication.setApplicationName("MergeInputSourceJourney")
    yield SimpleNamespace(page=page, shell=shell, jobs=jobs, scope=qt_test_scope)
    if page._merge_dialog is not None:
        dialog = page._merge_dialog
        dialog._stop()
        wait(qt_test_scope, lambda: dialog._task is None)
        dialog.close()
    page.request_background_shutdown()
    wait(qt_test_scope, lambda: not page.has_active_background_work())
    jobs.shutdown()
    QSettings.setDefaultFormat(old[0])
    QCoreApplication.setOrganizationName(old[1])
    QCoreApplication.setApplicationName(old[2])


def open_inspector(o):
    QTest.mouseClick(o.page.merge_button, Qt.LeftButton)
    wait(o.scope, lambda: o.page._merge_dialog is not None and o.page._merge_dialog.isVisible())
    return o.page._merge_dialog


def real_chooser(monkeypatch, paths, theme):
    from qt_app import training_merge_dialog as module
    def choose(parent, title, *_args, **_kwargs):
        dialog = QFileDialog(parent, title, str(paths[0].parent))
        dialog.setOption(QFileDialog.DontUseNativeDialog, True)
        dialog.setFileMode(QFileDialog.ExistingFiles)
        dialog.setNameFilter("Safetensors files (*.safetensors)")
        dialog.setHistory([str(paths[0].parent)])
        dialog.setSidebarUrls([QUrl.fromLocalFile(str(paths[0].parent))])
        errors = []
        deadline = QTimer(dialog); deadline.setSingleShot(True)
        deadline.timeout.connect(dialog.reject)
        def drive():
            try:
                edit = dialog.findChild(QLineEdit, "fileNameEdit")
                assert edit is not None
                edit.setFocus()
                QTest.keyClicks(edit, " ".join('"' + path.name + '"' for path in paths))
                capture(dialog, theme, "01-real-widget-chooser")
                box = dialog.findChild(QDialogButtonBox)
                button = box.button(QDialogButtonBox.Open)
                assert button is not None and button.isEnabled()
                QTest.mouseClick(button, Qt.LeftButton)
            except Exception as exc:
                errors.append(exc); dialog.reject()
        QTimer.singleShot(100, drive)
        deadline.start(5000)
        result = dialog.exec()
        deadline.stop()
        assert not errors, errors
        assert result == QDialog.Accepted
        return dialog.selectedFiles(), "Safetensors"
    monkeypatch.setattr(module.QFileDialog, "getOpenFileNames", choose)


@pytest.mark.parametrize("theme", ["light", "dark"])
def test_training_entry_real_chooser_inspection_details_and_help(entry, tmp_path, monkeypatch, theme):
    from qt_app.theme import apply_theme
    from qt_app import training_merge_dialog as module
    o = entry; apply_theme(o.scope.app, theme)
    inputs = tmp_path / "generated-inputs"; inputs.mkdir()
    paths = [adapter_file(inputs, "left.safetensors"), adapter_file(inputs, "right.safetensors", rank=2)]
    before = [p.read_bytes() for p in paths]
    capture(o.shell, theme, "00-training-entry")
    d = open_inspector(o)
    real_chooser(monkeypatch, paths, theme)
    QTest.mouseClick(d.add_button, Qt.LeftButton)
    assert d._paths == tuple(str(p) for p in paths)
    assert d.inspect_button.isEnabled()
    capture(d, theme, "02-selected")
    QTest.mouseClick(d.inspect_button, Qt.LeftButton)
    wait(o.scope, lambda: d._task is None and d._review is not None)
    assert "Input inspection complete" in d.status.text()
    assert "unavailable" in d.hold.text()
    assert not any("merge" in button.text().lower() and button.text() != "Feedback…"
                   for button in d.findChildren(QPushButton))
    capture(d, theme, "03-result")
    QTest.mouseClick(d.details_button, Qt.LeftButton)
    assert d.details.isVisible() and "Input precision: F32" in d.details.toPlainText()
    capture(d, theme, "04-details")
    d.raise_(); d.activateWindow(); d.details.setFocus()
    o.scope.settle(4)
    QTest.keyClick(d.details, Qt.Key_F1)
    wait(o.scope, lambda: d.help_button._help_dialog is not None and d.help_button._help_dialog.isVisible())
    help_dialog = d.help_button._help_dialog
    capture(help_dialog, theme, "05-help")
    help_dialog.guide.setFocus()
    QTest.keyClick(help_dialog.guide, Qt.Key_End, Qt.ControlModifier)
    capture(help_dialog, theme, "05b-help-end")
    help_dialog.close()
    QTest.mouseClick(o.page.merge_button, Qt.LeftButton)
    assert o.page._merge_dialog is d and d._review is not None
    for index in (1, 2):
        QTest.mouseClick(d.operation, Qt.LeftButton)
        QTest.keyClick(d.operation, Qt.Key_Down)
        QTest.keyClick(d.operation, Qt.Key_Return)
        assert d.operation.currentIndex() == index
        assert d._review is None and d._task is None
        QTest.mouseClick(d.inspect_button, Qt.LeftButton)
        wait(o.scope, lambda: d._task is None and d._review is not None)
        assert "unavailable" in d.hold.text() and "no qualified model mapping" in d.status.text()
    capture(d, theme, "06-other-operation-held")
    assert [p.read_bytes() for p in paths] == before
    assert sorted(p.name for p in inputs.iterdir()) == ["left.safetensors", "right.safetensors"]
    QTest.mouseClick(d.close_button, Qt.LeftButton)
    wait(o.scope, lambda: o.page._merge_dialog is None)
    assert not o.page._shutdown


class Reading(QDialog):
    refuse = True
    def closeEvent(self, event):
        if self.refuse: event.ignore()
        else: super().closeEvent(event)


@pytest.mark.parametrize("theme", ["light", "dark"])
def test_slow_work_reading_refusal_stop_close_and_deliberate_retry(entry, tmp_path, monkeypatch, theme):
    from qt_app import training_merge_dialog as module
    from qt_app.theme import apply_theme
    o = entry; apply_theme(o.scope.app, theme)
    paths = [adapter_file(tmp_path, "left.safetensors"), adapter_file(tmp_path, "right.safetensors", rank=2)]
    monkeypatch.setattr(module.QFileDialog, "getOpenFileNames", lambda *_a, **_k: ([str(p) for p in paths], ""))
    d = open_inspector(o)
    QTest.mouseClick(d.add_button, Qt.LeftButton)
    entered, release = Event(), Event()
    original = module.inspect_merge_inputs; calls = []
    def delayed(*args, **kwargs):
        calls.append(get_ident()); entered.set()
        kwargs["progress"](0, 0, "Generated delayed inspection")
        release.wait(8)
        return original(*args, **kwargs)
    monkeypatch.setattr(module, "inspect_merge_inputs", delayed)
    reader = None
    try:
        QTest.mouseClick(d.inspect_button, Qt.LeftButton)
        wait(o.scope, entered.is_set)
        assert calls[0] != get_ident()
        QTest.qWait(250)
        assert not d._scope.physically_drained() and d.stop_button.isEnabled()
        capture(d, theme, "slow-00-progress")
        reader = Reading(d); reader.setProperty("collectigenLearningLibraryOwner", True)
        reader.show()
        QTest.mouseClick(d.stop_button, Qt.LeftButton)
        assert not d._cancel_requested
        assert o.page.request_background_shutdown()
        assert not o.page._shutdown and not d._cancel_requested
        reader.refuse = False; reader.close()
        QTest.mouseClick(d.stop_button, Qt.LeftButton)
        assert d._cancel_requested and d._task is not None
        assert not d.close() and d.isVisible()
        assert not d._scope.physically_drained()
        capture(d, theme, "slow-01-stopping")
    finally:
        if reader is not None:
            reader.refuse = False; reader.close()
        release.set()
    wait(o.scope, lambda: d._task is None)
    assert d._scope.physically_drained()
    assert len(calls) == 1 and d._review is None and d.isVisible()
    assert "Inspection stopped" in d.status.text()
    assert getattr(d, "_collectigen_learning_notice", None) is None
    capture(d, theme, "slow-02-stopped")
    o.page.resume_after_cancelled_shutdown()
    QTest.mouseClick(d.inspect_button, Qt.LeftButton)
    wait(o.scope, lambda: d._task is None and d._review is not None)
    assert len(calls) == 2
    assert getattr(d, "_collectigen_learning_notice", None) is None
    capture(d, theme, "slow-03-deliberate-retry")


@pytest.mark.parametrize("theme", ["light", "dark"])
def test_invalid_chooser_errors_incompatibility_and_manual_correction(entry, tmp_path, monkeypatch, theme):
    from qt_app import training_merge_dialog as module
    from qt_app.theme import apply_theme
    o = entry; apply_theme(o.scope.app, theme); d = open_inspector(o)
    monkeypatch.setattr(module.QFileDialog, "getOpenFileNames", lambda *_a, **_k: ([], ""))
    QTest.mouseClick(d.add_button, Qt.LeftButton)
    assert d._paths == () and not d.inspect_button.isEnabled()
    left = adapter_file(tmp_path, "left.safetensors")
    bad = tmp_path / "bad.safetensors"; bad.write_bytes(b"generated invalid container")
    choice = [[str(left), str(bad)]]
    monkeypatch.setattr(module.QFileDialog, "getOpenFileNames", lambda *_a, **_k: (choice[0], ""))
    QTest.mouseClick(d.add_button, Qt.LeftButton)
    QTest.mouseClick(d.inspect_button, Qt.LeftButton)
    wait(o.scope, lambda: d._task is None)
    assert "could not finish" in d.status.text() and d.inspect_button.isEnabled()
    capture(d, theme, "error-00-retry")
    d.files.selectAll(); QTest.mouseClick(d.remove_button, Qt.LeftButton)
    right = adapter_file(tmp_path, "right.safetensors", module="networks.lora_krea2", rank=2)
    choice[0] = [str(left), str(right)]
    QTest.mouseClick(d.add_button, Qt.LeftButton)
    QTest.mouseClick(d.inspect_button, Qt.LeftButton)
    wait(o.scope, lambda: d._task is None and d._review is not None)
    assert "Cross-family" in d.status.text()
    capture(d, theme, "error-01-incompatible")
