"""Synthetic startup assistance; not a complete application launch journey."""
import json
import os
import subprocess
import sys
import textwrap
from pathlib import Path

from PySide6.QtCore import Qt, QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication


def test_startup_worker_hold_reaches_visible_assistance_and_exits(tmp_path):
    script = textwrap.dedent('''
        import sys
        from pathlib import Path
        from unittest.mock import patch
        from PySide6.QtCore import Qt, QTimer
        from PySide6.QtTest import QTest
        from PySide6.QtWidgets import QApplication
        import core, qt_main, qt_app
        from core import application_migrations
        from core.knowledge_pack import KnowledgePackRecoveryHold
        from qt_app import main_window
        from qt_app.startup_recovery import StartupRecoveryDialog
        root = Path(sys.argv[1]); root.mkdir()
        settings = core.AppSettings()
        settings.check_dependencies_on_startup = False
        def held(**_):
            raise KnowledgePackRecoveryHold("Verified recovery requires review.", root / "backups")
        def forbidden_window(**_):
            raise AssertionError("Main window opened past recovery hold")
        original_exec = StartupRecoveryDialog.exec
        seen = []
        def guided_exec(dialog):
            def drive():
                assert dialog.isVisible()
                assert not QApplication.instance().quitOnLastWindowClosed()
                QTest.mouseClick(dialog.copy_button, Qt.LeftButton)
                assert QApplication.clipboard().text() == dialog.diagnostic
                seen.append("copied")
                QTest.mouseClick(dialog.close_button, Qt.LeftButton)
            QTimer.singleShot(50, drive)
            return original_exec(dialog)
        with patch.object(core, "APP_ROOT", root), \\
             patch.object(core, "AppState", held), \\
             patch.object(core.AppSettings, "load", return_value=settings), \\
             patch.object(qt_app, "TagManagerWindow", forbidden_window), \\
             patch.object(main_window, "run_settings_recovery_preflight", return_value=True), \\
             patch.object(application_migrations, "run_application_migrations"), \\
             patch.object(qt_main, "_enable_native_crash_trace"), \\
             patch.object(StartupRecoveryDialog, "exec", guided_exec):
            result = qt_main._start_application()
        assert result == 1 and seen == ["copied"], (result, seen)
        print("startup assistance visible, copied, closed")
    ''')
    result = subprocess.run([sys.executable, "-c", script, str(tmp_path / "app")],
        cwd=Path(__file__).resolve().parents[1], capture_output=True, text=True,
        timeout=25, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    assert result.returncode == 0, result.stderr
    assert "startup assistance visible, copied, closed" in result.stdout


def test_typed_startup_hold_has_explicit_copy_and_close(monkeypatch, tmp_path, qt_test_scope):
    import qt_main
    from core.knowledge_pack import KnowledgePackRecoveryHold
    from qt_app.startup_recovery import StartupRecoveryDialog
    folder = tmp_path / "backups" / "knowledge-pack-import"
    folder.mkdir(parents=True)
    receipt = folder / "recovery.json"; receipt.write_bytes(b"synthetic pending evidence")
    backup = folder / "before.json"; backup.write_bytes(b"synthetic original")
    before = {p:p.read_bytes() for p in (receipt, backup)}
    failure = qt_main._startup_failure(KnowledgePackRecoveryHold(
        "Newer saved Knowledge requires review.", folder))
    errors = []
    clipboard = QApplication.clipboard()
    previous = clipboard.text()
    clipboard.setText("unchanged until explicit copy")
    monkeypatch.setattr(qt_main, "_native_error", lambda *_:errors.append("unexpected native fallback"))
    def drive():
        dialog = QApplication.activeModalWidget()
        try:
            assert isinstance(dialog, StartupRecoveryDialog)
            assert clipboard.text() == "unchanged until explicit copy"
            assert dialog.copy_button.isVisible() and dialog.close_button.isVisible()
            QTest.mouseClick(dialog.copy_button, Qt.LeftButton)
            assert clipboard.text() == dialog.diagnostic
            assert "Diagnostic copied" in dialog.status.text()
            assert "synthetic original" not in clipboard.text()
            assert {p:p.read_bytes() for p in before} == before
            QTest.mouseClick(dialog.close_button, Qt.LeftButton)
        except BaseException as exc:
            errors.append(str(exc))
            if dialog is not None: dialog.reject()
    try:
        QTimer.singleShot(0, drive)
        qt_main._present_startup_failure(failure)
        assert not errors, errors
        assert {p:p.read_bytes() for p in before} == before
    finally:
        clipboard.setText(previous)


def test_startup_generic_and_dialog_failure_keep_native_fallback(monkeypatch, qt_test_scope):
    import qt_main
    from qt_app.startup_recovery import StartupRecoveryDialog
    shown = []
    monkeypatch.setattr(qt_main, "_native_error", lambda title, text:shown.append((title,text)) or True)
    generic = qt_main._startup_failure(RuntimeError("knowledge-pack-recovery-held"))
    assert not generic.reason_code
    qt_main._present_startup_failure(generic)
    assert "could not open its local application state" in shown[-1][1]
    def unavailable(*_): raise RuntimeError("Qt surface unavailable")
    monkeypatch.setattr(StartupRecoveryDialog, "exec", unavailable)
    qt_main._present_startup_failure(qt_main.StartupFailure(
        "Receipt could not be verified.", "knowledge-pack-recovery-held", "synthetic/recovery"))
    assert "Keep backups and receipts unchanged" in shown[-1][1]
    assert "Restarting alone" in shown[-1][1]


def test_startup_recovery_long_plaintext_is_bounded(qt_test_scope):
    from qt_app.startup_recovery import StartupRecoveryDialog
    from qt_app.theme import apply_theme
    from PySide6.QtGui import QFont, QFontDatabase, QImage, QPainter
    if os.name == "nt":
        fonts = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
        for name in ("segoeui.ttf", "segoeuib.ttf"):
            assert QFontDatabase.addApplicationFont(str(fonts/name)) >= 0
        qt_test_scope.app.setFont(QFont("Segoe UI", 10))
    theme = os.environ.get("COLLECTIGEN_STARTUP_RECOVERY_THEME", "dark")
    apply_theme(qt_test_scope.app, theme, False)
    dialog = qt_test_scope.show(StartupRecoveryDialog(
        "<b>Unverified state</b> " + "Retain the diagnostic. "*90,
        "synthetic/backups/knowledge-pack-import", reason_code="knowledge-pack-recovery-held"))
    dialog.resize(680, 380)
    qt_test_scope.settle(2)
    assert "<b>Unverified state</b>" in dialog.details.toPlainText()
    assert dialog.details.height() <= 160
    assert dialog.copy_button.isVisible() and dialog.close_button.isVisible()
    capture_root = os.environ.get("COLLECTIGEN_STARTUP_RECOVERY_CAPTURE_DIR")
    if capture_root:
        import qt_visual_test as visual
        from tools.test_evidence import claim_output_directory
        output = claim_output_directory(Path(capture_root))
        canvas = QImage(1920, 1080, QImage.Format_ARGB32)
        canvas.fill(dialog.palette().window().color())
        painter = QPainter(canvas)
        painter.drawPixmap((1920-dialog.width())//2, (1080-dialog.height())//2, dialog.grab())
        painter.end()
        assert canvas.save(str(output / "startup_recovery.png"))
        issues = visual.inspect(dialog)
        assert not issues, issues
        (output / "report.json").write_text(json.dumps({
            "scope":"synthetic startup recovery component; not full launch",
            "theme":theme, "issues":issues,
        }, indent=2), encoding="utf-8")
