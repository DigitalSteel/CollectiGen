import pytest

from core.training_file_inventory import SoftwareInventoryService
from core.training_preflight import ContainedRuntimeQualificationService
from core.training_process import ProcessInventory, TrainingProcessError


@pytest.mark.parametrize("extra, expected", [
    ("#import site\n", None),
    ("..\\..\\..\nimport site\n", "requires only"),
    ("import site\n", "requires only"),
    ("AMBIGUOUS", "Ambiguous"),
    ("MISSING_ZIP", "requires only"),
])
def test_embedded_worker_startup_requires_exact_local_layout(tmp_path, extra, expected):
    root = tmp_path / "python"
    root.mkdir()
    (root / "python.exe").write_bytes(b"inert executable")
    if extra != "MISSING_ZIP":
        (root / "python313.zip").write_bytes(b"inert standard library")
    tail = "" if extra in {"AMBIGUOUS", "MISSING_ZIP"} else extra
    (root / "python313._pth").write_text("python313.zip\n.\n" + tail, encoding="ascii")
    if extra == "AMBIGUOUS":
        (root / "python._pth").write_text("python313.zip\n.\n", encoding="ascii")
    manifest = tmp_path / "inventory.json"
    owner = SoftwareInventoryService()
    capture = owner.capture(root)
    owner.save(capture, manifest)
    inventory = ProcessInventory(str(root), str(manifest), capture.fingerprint,
                                 len(capture.files), capture.byte_count)
    create = ContainedRuntimeQualificationService.from_reviewed_worker_inventory
    if expected:
        with pytest.raises(TrainingProcessError, match=expected):
            create(inventory, "python.exe")
    else:
        assert create(inventory, "python.exe")._worker_inventory == inventory
