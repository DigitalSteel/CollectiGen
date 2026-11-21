import sys
import pytest
from core import training_preflight, video_decoder, video_output_processing


def test_frozen_unbound_routes_refuse_before_spawn_or_bundle(monkeypatch, tmp_path):
    def denied(*args, **kwargs):
        pytest.fail("Unbound route attempted external work")
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(video_decoder.subprocess, "Popen", denied)
    from core import training_dataset_binding
    monkeypatch.setattr(training_dataset_binding, "write_verification_bundle", denied)
    with pytest.raises(video_decoder.VideoDecodeError, match="admitted Video decoder"):
        video_decoder._launch_worker()
    with pytest.raises(video_output_processing.VideoOutputProcessingError, match="admitted worker interpreter"):
        video_output_processing._launch_worker()
    service = object.__new__(training_preflight.ContainedRuntimeQualificationService)
    with pytest.raises(training_preflight.TrainingProcessError, match="admitted worker interpreter"):
        service._run({"operation": "dataset_admission"}, tmp_path, None, worker="synthetic")
    assert list(tmp_path.iterdir()) == []


def test_frozen_decoder_keeps_admitted_interpreter_path(monkeypatch, tmp_path):
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    binding = object()
    program = str(tmp_path / "python.exe")
    calls = []
    def admitted(value, *, check):
        assert value is binding
        return {"interpreter_path": program}
    def capture(argv, **kwargs):
        calls.append(argv)
    monkeypatch.setattr(video_decoder, "_runtime_payload", admitted)
    monkeypatch.setattr(video_decoder.subprocess, "Popen", capture)
    video_decoder._launch_worker(binding)
    assert calls[0][0] == program
    assert calls[0][1:4] == ["-I", "-B", "-u"]
    assert calls[0][-2] == "--runtime-binding"
