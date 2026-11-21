from pathlib import Path
from tools.build_manager_distribution import BuildHold, digest, json_bytes, stage_training_worker, tree_inventory


def test_exact_worker_stage(tmp_path):
    worker = tmp_path / "worker"
    child = tmp_path / "current"
    (worker / "Lib").mkdir(parents=True)
    child.mkdir()
    (worker / "python.exe").write_bytes(b"inert interpreter")
    (worker / "Lib" / "probe.py").write_bytes(b"inert dependency")
    (child / "CollectiGenManager.exe").write_bytes(b"inert Manager")
    expected = tree_inventory(worker)
    pin = digest(json_bytes(expected))
    stage_training_worker(worker, pin, child)
    assert tree_inventory(child / "training-worker" / "python") == expected
    assert tree_inventory(worker) == expected
    assert (child / "CollectiGenManager.exe").read_bytes() == b"inert Manager"
    try:
        stage_training_worker(worker, pin, child)
    except BuildHold as error:
        assert "fresh_training_worker_stage" in str(error)
    else:
        raise AssertionError("Worker staging overwrote an existing destination")


def test_changed_and_mutable_worker_refuse_before_write(tmp_path):
    worker = tmp_path / "worker"
    child = tmp_path / "current"
    child.mkdir()
    worker.mkdir()
    exe = worker / "python.exe"
    exe.write_bytes(b"inert interpreter")
    pin = digest(json_bytes(tree_inventory(worker)))
    exe.write_bytes(b"changed")
    try:
        stage_training_worker(worker, pin, child)
    except BuildHold as error:
        assert "training_worker_input_changed" in str(error)
    else:
        raise AssertionError("Changed worker was staged")
    (worker / "data").mkdir()
    try:
        stage_training_worker(worker, digest(json_bytes(tree_inventory(worker))), child)
    except BuildHold as error:
        assert "mutable_or_private_payload" in str(error)
    else:
        raise AssertionError("Mutable worker folder was staged")
    assert not (child / "training-worker").exists()

def test_empty_directory_cannot_enter_signed_worker(tmp_path):
    worker = tmp_path / "worker"
    child = tmp_path / "current"
    child.mkdir()
    (worker / "Lib" / "empty").mkdir(parents=True)
    (worker / "python.exe").write_bytes(b"inert interpreter")
    (worker / "Lib" / "module.py").write_bytes(b"inert module")
    try:
        stage_training_worker(worker, digest(json_bytes(tree_inventory(worker))), child)
    except BuildHold as error:
        assert "training_worker_empty_directory_not_signed" in str(error)
    else:
        raise AssertionError("Worker with an unsigned empty directory was staged")
    assert list(child.iterdir()) == []
