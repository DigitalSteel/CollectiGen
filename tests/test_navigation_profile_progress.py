from __future__ import annotations

import io
import json
import runpy
import sys

import pytest


def _profiler():
    return runpy.run_path("tools/Profile-QtNavigation.py")


def test_navigation_profile_phase_progress_is_ordered_and_counted():
    profiler = _profiler()
    events = []
    phases = ("create session", "measure navigation", "write report")
    advance = profiler["_phase_progress"](
        phases,
        lambda phase, current, total: events.append((phase, current, total)),
    )

    for phase in phases:
        advance(phase)

    assert events == [
        ("create session", 1, 3),
        ("measure navigation", 2, 3),
        ("write report", 3, 3),
    ]


def test_navigation_profile_phase_progress_flushes_safe_status_line():
    profiler = _profiler()

    class FlushTrackingStream(io.StringIO):
        flushed = False

        def flush(self):
            self.flushed = True
            super().flush()

    stream = FlushTrackingStream()
    profiler["_emit_phase_progress"]("measuring warm navigation", 2, 6, stream=stream)

    assert stream.getvalue() == "Qt navigation profile: measuring warm navigation (2 of 6)\n"
    assert stream.flushed


@pytest.mark.parametrize("failure", [RuntimeError("synthetic"), SystemExit(1), KeyboardInterrupt()])
def test_navigation_failure_preserves_evidence_and_restores_exception_hook(tmp_path, monkeypatch, failure):
    profiler = _profiler()
    main = profiler["main"]
    output = tmp_path / "new-profile"
    original_hook = sys.excepthook

    def fail(args, owned_output):
        assert owned_output == output
        (output / "qt_navigation_profile.json").write_text(json.dumps({
            "status": "running", "evidence": {"synthetic": True},
            "measurements": [{"role": "synthetic"}],
        }), encoding="utf-8")
        sys.excepthook = lambda *_: None
        raise failure

    monkeypatch.setitem(main.__globals__, "_profile_navigation", fail)
    with pytest.raises(type(failure)) as caught:
        main(["--images", "0", "--output", str(output)])
    assert caught.value is failure
    assert sys.excepthook is original_hook
    report = json.loads((output / "qt_navigation_profile.json").read_text(encoding="utf-8"))
    assert report == {
        "status": "failed", "error_type": type(failure).__name__,
        "evidence": {"synthetic": True}, "measurements": [{"role": "synthetic"}],
    }


def test_navigation_failure_does_not_overwrite_another_run(tmp_path, monkeypatch):
    main = _profiler()["main"]
    output = tmp_path / "occupied"
    output.mkdir()
    receipt = output / "qt_navigation_profile.json"
    receipt.write_text('same receipt', encoding="utf-8")
    monkeypatch.setitem(main.__globals__, "_profile_navigation", lambda *_: pytest.fail("must not run"))
    with pytest.raises((FileExistsError, RuntimeError)):
        main(["--images", "0", "--output", str(output)])
    assert receipt.read_text(encoding="utf-8") == 'same receipt'


def test_navigation_uncaught_hook_records_type_and_keeps_original_diagnostic():
    profiler = _profiler()
    types, calls = [], []
    error = ValueError("synthetic")
    hook = profiler["_capture_uncaught"](types, lambda *args: calls.append(args))
    hook(ValueError, error, None)
    assert types == ["ValueError"]
    assert calls == [(ValueError, error, None)]
