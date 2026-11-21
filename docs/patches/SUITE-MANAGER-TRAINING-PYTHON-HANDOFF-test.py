from dataclasses import replace

import pytest

from core.training_file_inventory import SoftwareInventoryService
from core.training_preflight import ContainedRuntimeQualificationService
from core.training_process import ProcessInput, ProcessInventory, TrainingProcessError


def test_reviewed_inventory_produces_exact_python_pin(tmp_path):
    root = tmp_path / "worker"
    (root / "Scripts").mkdir(parents=True)
    python = root / "Scripts" / "python.exe"
    python.write_bytes(b"inert python fixture")
    manifest = tmp_path / "worker-inventory.json"
    software = SoftwareInventoryService()
    capture = software.capture(root)
    software.save(capture, manifest)
    inventory = ProcessInventory(str(root), str(manifest), capture.fingerprint,
                                 len(capture.files), capture.byte_count)
    create = ContainedRuntimeQualificationService.from_reviewed_worker_inventory
    service = create(inventory, "Scripts/python.exe")
    assert service._worker_python == ProcessInput.capture(python)
    assert service._worker_inventory == inventory
    with pytest.raises(TrainingProcessError, match="exact relative"):
        create(inventory, "../python.exe")
    with pytest.raises(TrainingProcessError, match="does not contain"):
        create(inventory, "python.exe")
    with pytest.raises(TrainingProcessError, match="identity differs"):
        create(replace(inventory, file_count=2), "Scripts/python.exe")
    python.write_bytes(b"changed python")
    with pytest.raises(TrainingProcessError, match="interpreter or inventory changed"):
        create(inventory, "Scripts/python.exe")
    manifest.write_bytes(b"changed manifest")
    with pytest.raises(TrainingProcessError, match="inventory changed"):
        create(inventory, "Scripts/python.exe")
