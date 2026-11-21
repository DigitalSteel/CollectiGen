import json, shutil, tempfile
from pathlib import Path
from core.background_jobs import BackgroundJobManager
from core.training_dataset_binding import ContainedDatasetPreparationService
from core.training_dataset_preparation import assess_manifest, digest
from core.training_file_inventory import SoftwareInventoryService
from core.training_package import TrainingPackageService
from core.training_process import ProcessInventory

runtime_dir = Path("worker-python-startup-7n_gzqwa").resolve()
runtime = runtime_dir / "python"
manifest = runtime_dir / "worker-inventory.json"
inventory = SoftwareInventoryService.load(runtime, manifest)
assert inventory.fingerprint == "407300932307aa5b273decc6c0af7329d25b5b0fc46e7b4a4602b90974da7d14"
assert SoftwareInventoryService().capture(runtime) == inventory
owner = ContainedDatasetPreparationService.from_reviewed_worker_inventory(
    ProcessInventory(str(runtime), str(manifest), inventory.fingerprint, len(inventory.files),
                     inventory.byte_count), "python.exe")
scratch = Path(tempfile.mkdtemp(prefix="training-worker-protocol-",dir=".")).resolve()
destination = scratch / "package"
shutil.copytree(Path("../training-export-fixture-sci1py2s/manual").resolve(), destination)
original = SoftwareInventoryService().capture(destination)
package = TrainingPackageService().verify(destination)
assert package.valid, package.issues
selection = dict(root=str(destination), package_fingerprint=package.package_fingerprint,
    manifest_sha256=digest(package.manifest),
    recipe=dict(rank=8,alpha=8,output_precision="fp16",gradient_checkpointing=False,schema_version=1))
work = scratch / "work"
work.mkdir()
jobs = BackgroundJobManager()
print("scratch",scratch,flush=True)
execute = owner.process.execute
def report_outcome(*args, **kwargs):
    assert Path(args[0].root) == work
    outcome = execute(*args, **kwargs)
    evidence = {"status": outcome.status, "message": outcome.message, "exit_code":outcome.exit_code,
                "tree_stopped":outcome.tree_stopped, "destination":str(outcome.destination),
                "journal_tip":outcome.journal_tip, "package_fingerprint":package.package_fingerprint}
    Path("worker-protocol-corrected-outcome.json").write_text(json.dumps(evidence,indent=2),encoding="utf-8")
    print(json.dumps(evidence),flush=True)
    return outcome
owner.process.execute = report_outcome
try:
    result = owner.check(selection, assess_manifest(package.manifest), work, jobs)
    assert SoftwareInventoryService().capture(destination) == original
    assert SoftwareInventoryService().capture(runtime) == inventory
    evidence = {key:result.get(key) for key in ("status","reason","preflight_receipt_sha256")}
    evidence["scratch"] = str(scratch)
    evidence["package_fingerprint"] = package.package_fingerprint
    evidence["python_inventory_sha256"] = inventory.fingerprint
    Path("worker-protocol-result.json").write_text(json.dumps(evidence,indent=2),encoding="utf-8")
    print(json.dumps(evidence))
    assert result["status"] == "held" and result["reason"] == "policy_held"
finally:
    jobs.shutdown(wait=True)
