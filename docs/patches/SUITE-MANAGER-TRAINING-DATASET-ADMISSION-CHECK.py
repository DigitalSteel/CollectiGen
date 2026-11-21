import json, tempfile
from dataclasses import asdict
from hashlib import sha256
from pathlib import Path

from core.background_jobs import BackgroundJobManager
from core.training_adapter_preview import SdxlLoraRecipe
from core.training_dataset_binding import ContainedDatasetPreparationService
from core.training_dataset_preparation import assess_manifest, digest
from core.training_file_inventory import SoftwareInventoryService
from core.training_process import ProcessInventory
from training_adapter_fixtures import adapter_package

runtime_dir = Path("worker-python-startup-7n_gzqwa").resolve()
runtime = runtime_dir / "python"
manifest = runtime_dir / "worker-inventory.json"
software = SoftwareInventoryService()
inventory = software.load(runtime, manifest)
assert inventory.fingerprint == "407300932307aa5b273decc6c0af7329d25b5b0fc46e7b4a4602b90974da7d14"
assert software.capture(runtime) == inventory
owner = ContainedDatasetPreparationService.from_reviewed_worker_inventory(
    ProcessInventory(str(runtime), str(manifest), inventory.fingerprint, len(inventory.files),
                     inventory.byte_count), "python.exe")
scratch = Path(tempfile.mkdtemp(prefix="training-admission-", dir=".")).resolve()
print("scratch", scratch, flush=True)
built, _, _ = adapter_package(scratch, count=3,
    image_specs=(("RGB", (1024, 1024), "PNG"),) * 3,
    roles=("training", "training", "holdout"),
    update_config={"target_model_version": "1.0", "repeats": 3, "epochs": 2, "batch_size": 2})
package = built.verification
assert package.valid
destination = Path(package.destination)
original = software.capture(destination)
selection = dict(root=str(destination), package_fingerprint=package.package_fingerprint,
    manifest_sha256=digest(package.manifest), recipe=asdict(SdxlLoraRecipe()))
summary = assess_manifest(package.manifest)
assert not summary["holds"], summary["holds"]
work = scratch / "work"
work.mkdir()
jobs = BackgroundJobManager()
execute = owner.process.execute
def report_outcome(plan, *args, **kwargs):
    assert Path(plan.root) == work
    outcome = execute(plan, *args, **kwargs)
    result = {"status":outcome.status, "message":outcome.message, "exit_code":outcome.exit_code,
              "tree_stopped":outcome.tree_stopped, "journal_tip":outcome.journal_tip}
    Path("worker-admission-process.json").write_text(json.dumps(result,indent=2),encoding="utf-8")
    assert outcome.exit_code == 0 and outcome.tree_stopped, result
    return outcome
owner.process.execute = report_outcome
try:
    result = owner.check(selection, summary, work, jobs)
    assert software.capture(destination) == original
    assert software.capture(runtime) == inventory
    evidence = {key:result.get(key) for key in ("status","reason","preflight_receipt_sha256","summary",
        "package_preparation_verified","selected_dataset_verified","execution_ready")}
    evidence.update(scratch=str(scratch), package_fingerprint=package.package_fingerprint,
                    runtime_inventory_sha256=inventory.fingerprint,
                    fixture_sha256=sha256(Path("training_adapter_fixtures.py").read_bytes()).hexdigest())
    Path("worker-admission-result.json").write_text(json.dumps(evidence,indent=2),encoding="utf-8")
    print(json.dumps(evidence))
    assert result["status"] == "admitted", result["reason"]
    assert result["summary"] == summary
    assert not result["execution_ready"]
finally:
    jobs.shutdown(wait=True)
