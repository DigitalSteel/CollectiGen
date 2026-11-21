from pathlib import Path
import subprocess
import sys
from unittest.mock import Mock


def test_native_trace_writes_code_locations_without_local_values(tmp_path):
    script = "\n".join((
        "import faulthandler, logging",
        "import qt_main",
        f"root = {str(tmp_path)!r}",
        "private_value = 'synthetic-local-value-must-not-appear'",
        "qt_main._enable_native_crash_trace(root, logging.getLogger('test'))",
        "assert faulthandler.is_enabled()",
        "faulthandler.dump_traceback(file=qt_main._native_crash_trace)",
        "faulthandler.disable()",
    ))
    result = subprocess.run(
        [sys.executable, "-c", script],
        cwd=Path(__file__).resolve().parents[1], capture_output=True, text=True,
        timeout=15, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    assert result.returncode == 0, result.stderr
    content = (tmp_path / "logs" / "native-crash.log").read_text(encoding="utf-8")
    assert "native fault trace" in content and '<string>' in content
    assert "synthetic-local-value-must-not-appear" not in content


def test_native_trace_retains_previous_output_and_rotates_oversized_log(monkeypatch, tmp_path):
    import qt_main
    import faulthandler

    enabled = Mock()
    monkeypatch.setattr(faulthandler, "is_enabled", lambda: False)
    monkeypatch.setattr(faulthandler, "enable", enabled)
    monkeypatch.setattr(qt_main, "_native_crash_trace", None)
    path = tmp_path / "logs" / "native-crash.log"
    path.parent.mkdir()
    previous = b"previous fault\n" + b"x" * (512 * 1024)
    path.write_bytes(previous)
    qt_main._enable_native_crash_trace(tmp_path, Mock())
    try:
        assert path.with_name("native-crash.previous.log").read_bytes() == previous
        assert path.stat().st_size < 1024
        enabled.assert_called_once_with(file=qt_main._native_crash_trace, all_threads=True)
    finally:
        qt_main._native_crash_trace.close()


def test_native_trace_unwritable_location_does_not_block_startup(monkeypatch, tmp_path):
    import qt_main
    import faulthandler

    monkeypatch.setattr(faulthandler, "is_enabled", lambda: False)
    enabled = Mock()
    monkeypatch.setattr(faulthandler, "enable", enabled)
    (tmp_path / "logs").write_text("synthetic conflicting file", encoding="utf-8")
    logger = Mock()
    qt_main._enable_native_crash_trace(tmp_path, logger)
    enabled.assert_not_called()
    logger.warning.assert_called_once()


def test_native_trace_preserves_callers_existing_handler(monkeypatch, tmp_path):
    import qt_main
    import faulthandler

    monkeypatch.setattr(faulthandler, "is_enabled", lambda: True)
    qt_main._enable_native_crash_trace(tmp_path, Mock())
    assert not (tmp_path / "logs").exists()
