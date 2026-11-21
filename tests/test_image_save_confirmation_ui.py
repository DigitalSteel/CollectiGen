"""Metadata confirmation names the caller's actual save authority."""

import json
import os
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from PySide6.QtCore import Qt, QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QMessageBox


@pytest.mark.parametrize("pending", [True, False])
@pytest.mark.parametrize("accept", [True, False])
def test_metadata_confirmation_context(monkeypatch, tmp_path, qt_test_scope, pending, accept):
    import qt_app.image_data_editor as editor_module

    difference = SimpleNamespace(
        will_write=True, added_tags=["blue shirt"], removed_tags=[],
        added_descriptions=["A synthetic training image."],
        removed_descriptions=[], order_changed=False,
    )
    preview = SimpleNamespace(
        errors=[], metadata_portability_replacements=0,
        difference=lambda _target: difference,
    )
    service = SimpleNamespace(
        preview=Mock(return_value=preview), apply=Mock(return_value=SimpleNamespace(errors=[])),
    )
    monkeypatch.setattr(editor_module, "ImageKnowledgeReconciliationService", lambda *_a, **_k: service)
    record = SimpleNamespace(image_path=tmp_path/"synthetic.png")
    errors = []
    observed = []
    timer = QTimer()
    timer.setInterval(20)

    def answer():
        dialog = next((widget for widget in QApplication.topLevelWidgets()
                       if isinstance(widget, QMessageBox) and widget.isVisible()), None)
        if dialog is None:
            return
        timer.stop()
        try:
            assert dialog.windowTitle() == ("Review Metadata before saving" if pending else "Update image Metadata")
            assert dialog.button(QMessageBox.Yes).text() == ("Continue Save" if pending else "Update Metadata")
            assert dialog.button(QMessageBox.No).text() == ("Return to Editor" if pending else "Skip Metadata")
            assert ("leaves those edits pending" if pending else "TXT unchanged") in dialog.text()
            assert "blue shirt" in dialog.detailedText()
            assert "A synthetic training image." in dialog.detailedText()
            observed.append(True)
            capture_root = os.environ.get("COLLECTIGEN_SAVE_CONFIRM_CAPTURE_DIR")
            if capture_root:
                import qt_visual_test as visual
                from PySide6.QtGui import QFont, QFontDatabase
                from qt_app.theme import apply_theme
                from tools.test_evidence import build_test_evidence, claim_output_directory
                from version import VERSION
                theme = os.environ.get("COLLECTIGEN_SAVE_CONFIRM_THEME", "dark")
                if os.name == "nt":
                    font_root = Path(os.environ.get("WINDIR", "C:/Windows"))/"Fonts"
                    for name in ("segoeui.ttf", "segoeuib.ttf"):
                        assert QFontDatabase.addApplicationFont(str(font_root/name)) >= 0
                    qt_test_scope.app.setFont(QFont("Segoe UI", 10))
                apply_theme(qt_test_scope.app, theme, False)
                output = claim_output_directory(Path(capture_root)/f"{pending}-{accept}")
                monkeypatch.setattr(visual, "OUTPUT", output)
                capture = visual.capture(qt_test_scope.app, dialog, "metadata_confirmation", 680, 440)
                assert not capture["issues"], capture["issues"]
                evidence = build_test_evidence(Path(__file__).resolve().parents[1], VERSION, Path(__file__))
                (output/"report.json").write_text(json.dumps({**evidence, "scope": "Synthetic Metadata save confirmation", "captures": [capture]}, indent=2), encoding="utf-8")
            QTest.mouseClick(dialog.button(QMessageBox.Yes if accept else QMessageBox.No), Qt.LeftButton)
        except Exception as exc:
            errors.append(exc)
            dialog.done(QMessageBox.No)

    timer.timeout.connect(answer)
    timer.start()
    # Bound even an unexpected dialog state, without a synchronous driver click.
    timeout = QTimer()
    timeout.setSingleShot(True)
    def abort():
        errors.append(AssertionError("Metadata confirmation did not finish"))
        for widget in QApplication.topLevelWidgets():
            if isinstance(widget, QMessageBox) and widget.isVisible():
                widget.done(QMessageBox.No)
    timeout.timeout.connect(abort)
    timeout.start(10000)
    try:
        result = editor_module.reconcile_embedded_with_preview(
            None, record, object(), pending_editor_save=pending,
        )
    finally:
        timer.stop()
        timeout.stop()
    assert not errors, errors
    assert observed
    assert result is accept
    if accept:
        service.apply.assert_called_once_with(preview, targets=("metadata",), record=record)
    else:
        service.apply.assert_not_called()
