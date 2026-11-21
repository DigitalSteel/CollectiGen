import pytest

from core.training_preflight import ContainedRuntimeQualificationService, runtime
from core.training_process import ProcessInput, TrainingProcessError


@pytest.mark.parametrize("role", ["source", "environment", "python_base", "dataset_admission", "selected_dataset"])
def test_preflight_rejects_interpreter_from_inspected_root_before_reading(role, tmp_path, monkeypatch):
    software = tmp_path / "selected"
    python = software / "Scripts" / "python.exe"
    pin = ProcessInput(str(python), (), "0" * 64)
    service = ContainedRuntimeQualificationService(worker_python=pin)

    def forbidden(*args, **kwargs):
        pytest.fail("Preflight touched the selected interpreter")
    monkeypatch.setattr(ProcessInput, "capture", forbidden)

    if role == "dataset_admission":
        request = {"operation": role, "selection": {"root": str(software)}}
    elif role == "selected_dataset":
        descriptor = object()
        def read_selection(value):
            assert value is descriptor
            return {"root": str(software)}
        monkeypatch.setattr(runtime.dataset_preparation, "read_selection", read_selection)
        request = {role: {"memory": descriptor}}
    else:
        request = {role: str(tmp_path / "unused" / ".." / "selected")}
    with pytest.raises(TrainingProcessError, match="outside the selected software and package roots"):
        service._run(request, tmp_path, None, worker="synthetic")
    assert not list(tmp_path.iterdir())
