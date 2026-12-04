"""Synthetic Anima adapter and fixed worker checks; never load real model weights."""
from __future__ import annotations

from dataclasses import replace
from hashlib import sha256
import json
from pathlib import Path
import struct
from types import SimpleNamespace

import pytest

from core import training_anima as anima
from core import training_anima_worker as worker
from core.training_file_inventory import SoftwareInventoryService
from core.training_process import TrainingProcessService, _bytes
from core.training_process import TrainingProcessResult, TrainingRunJournal
from tools import qualify_training_anima as qualify_cli


def safetensors(path, *, changed=True, nonfinite=False, adapter=False):
    rows = [("lora_unet_block_lora_down.weight", struct.pack("<f", 1.0)),
        ("lora_unet_block_lora_up.weight", struct.pack("<f", float("inf") if nonfinite else 0.25 if changed else 0.0))]
    if adapter:
        rows.extend((f"net.llm_adapter.blocks.{index}.weight", struct.pack("<f", 1.0))
            for index in range(100))
    header = {}; offset = 0
    for name, data in rows:
        header[name] = {"dtype": "F32", "shape": [1], "data_offsets": [offset, offset + len(data)]}
        offset += len(data)
    raw_header = json.dumps(header, separators=(",", ":")).encode()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(struct.pack("<Q", len(raw_header)) + raw_header + b"".join(data for _, data in rows))
    return path


def test_resource_only_contract_is_exact_training_scope_and_does_no_io(monkeypatch):
    monkeypatch.setattr(Path, "stat", lambda *a, **k: pytest.fail("Pure resource contract must not inspect paths"))
    contract = anima.anima_resource_contract(workflow_kind="training", profile_id=anima.RESOURCE_PROFILE_ID,
        adapter_id=anima.RESOURCE_ADAPTER_ID, adapter_version=anima.SOURCE_REVISION, main_resource_id=anima.BASE_ID)
    assert tuple(row.resource_id for row in contract.requirements) == (anima.BASE_ID, anima.QWEN_ID, anima.VAE_ID)
    assert tuple(row.role for row in contract.requirements) == ("unet", "text_encoder", "vae")
    for changes in ({"workflow_kind": "generation"}, {"adapter_version": "other"}, {"main_resource_id": "sha256:" + "f" * 64},
                    {"profile_id": "other"}, {"adapter_id": "other"}):
        values = dict(workflow_kind="training", profile_id=anima.RESOURCE_PROFILE_ID,
            adapter_id=anima.RESOURCE_ADAPTER_ID, adapter_version=anima.SOURCE_REVISION, main_resource_id=anima.BASE_ID)
        values.update(changes)
        with pytest.raises(anima.AnimaError, match="exact pinned"):
            anima.anima_resource_contract(**values)


def test_resource_structure_guards_protected_path_before_header(tmp_path, monkeypatch):
    from core.model_resource_registry import inspect_model_resource, ModelResourceError
    base = safetensors(tmp_path / "base.safetensors", adapter=True)
    inspection = inspect_model_resource(base)
    monkeypatch.setattr(anima, "BASE_ID", inspection.resource_id)
    contract = anima.anima_resource_contract(workflow_kind="training", profile_id=anima.RESOURCE_PROFILE_ID,
        adapter_id=anima.RESOURCE_ADAPTER_ID, adapter_version=anima.SOURCE_REVISION, main_resource_id=anima.BASE_ID)
    monkeypatch.setattr(anima, "_embedded_llm_adapter", lambda *a: pytest.fail("Protected file header must not be read"))
    with pytest.raises(ModelResourceError, match="separate"):
        anima.verify_anima_resource_structure(contract, inspection, protected_roots=(base,))


def _fixture(tmp_path, monkeypatch):
    source = tmp_path / "source"; source.mkdir()
    script = source / "anima_train_network.py"
    script.write_bytes(b"synthetic inspected entry")
    monkeypatch.setattr(anima, "SOURCE_SCRIPT_SHA256", sha256(script.read_bytes()).hexdigest())
    monkeypatch.setattr(worker, "SCRIPT_SHA", sha256(script.read_bytes()).hexdigest())
    config = source / "configs/qwen3_06b/config.json"
    config.parent.mkdir(parents=True); config.write_bytes(b"{}")
    monkeypatch.setattr(anima, "CONFIG_SHA256", {"configs/qwen3_06b/config.json": sha256(b"{}").hexdigest()})
    catalog = tmp_path / "catalog.json"
    catalog.write_bytes(_bytes({"schema_version": 1, "source_revision": anima.SOURCE_REVISION,
        "files": {"anima_train_network.py": [sha256(script.read_bytes()).hexdigest()]}}))
    monkeypatch.setattr(anima, "CATALOG_PATH", catalog)
    package = tmp_path / "package"; package.mkdir()
    (package / "collectigen-training-manifest.json").write_bytes(b"synthetic manifest")
    environment = tmp_path / "environment"; (environment / "Scripts").mkdir(parents=True)
    (environment / "Lib/site-packages").mkdir(parents=True)
    (environment / "Scripts/python.exe").write_bytes(b"nonexecutable fixture")
    python_base = tmp_path / "python-base"; python_base.mkdir()
    (python_base / "python.exe").write_bytes(b"nonexecutable fixture")
    env_manifest = tmp_path / "environment-inventory.json"
    base_manifest = tmp_path / "base-inventory.json"
    SoftwareInventoryService.save(SoftwareInventoryService().capture(environment), env_manifest)
    SoftwareInventoryService.save(SoftwareInventoryService().capture(python_base), base_manifest)
    models = [safetensors(tmp_path / name, adapter=index == 0, changed=index != 2)
        for index, name in enumerate(("base.safetensors", "qwen.safetensors", "vae.safetensors"))]
    settings = anima.AnimaSettings()
    manifest = {"training_configuration": {"target": {"model_family": "Anima",
        "model_version": "Base v1.0", "base_model_id": anima.BASE_ID},
        "expected_output": {"kind": "lora"},
        "image_preparation": {"target_resolution": settings.resolution},
        "weighting": {"repeats": 1, "epochs": 2},
        "optimization_request": {"batch_size": 1, "gradient_accumulation": 1,
            "learning_rate": settings.learning_rate, "seed": settings.seed}},
        "counts": {"training": 1}}
    verification = SimpleNamespace(valid=True, manifest=manifest,
        package_fingerprint="a" * 64, destination=package)
    registry = SimpleNamespace(snapshot=lambda: ({}, "synthetic-registry"), resolve=lambda reference, **_kwargs: SimpleNamespace(
        status="identity_verified", inspection=SimpleNamespace(path=models[
            (anima.BASE_ID, anima.QWEN_ID, anima.VAE_ID).index(reference)])))
    monkeypatch.setattr(anima.TrainingRuntimeQualificationService, "inspect",
        lambda *_args, **_kwargs: SimpleNamespace(probe_ready=True, fingerprint="b" * 64))
    selection = anima.AnimaSelection(package, source, environment, python_base,
        env_manifest, base_manifest)
    service = anima.AnimaTrainingService(registry, packages=SimpleNamespace(
        verify=lambda *_args, **_kwargs: verification))
    return service, selection, settings, package, models


def test_normal_admission_stays_unqualified_while_exact_trial_can_prepare(tmp_path, monkeypatch):
    service, selection, settings, package, models = _fixture(tmp_path, monkeypatch)
    normal = service.preview(selection, settings)
    assert not normal.ready and "anima_runtime_not_qualified" in normal.issues
    forged = tmp_path / "forged-qualification.json"
    forged.write_bytes(_bytes({"schema_version": 1,
        "kind": "collectigen_anima_base_qualification",
        "binding": anima._qualification_binding("b" * 64),
        "trials": [{"path": str(tmp_path / "absent.json"), "sha256": "a" * 64,
            "run_id": "b" * 32, "output_id": anima.BASE_ID}], "quality": "unmeasured"}))
    assert not service.preview(selection, settings, qualification_path=forged).ready
    trial = service.preview_trial(selection, settings)
    assert trial.ready and trial.mode == "trial"
    with pytest.raises(anima.AnimaError, match="trial review"):
        service.prepare(trial, tmp_path, "run")
    prepared = service.prepare_trial(trial, tmp_path, "run")
    assert prepared.plan.schema_version == 3
    assert prepared.plan.environment_profile == "local-processing-v1"
    assert len(prepared.plan.inventories) == 4
    assert prepared.plan.command[6] == str(anima.WORKER)
    assert prepared.plan.inputs[0].path == str(selection.environment_root / "Scripts/python.exe")
    assert not prepared.plan.destination.exists()
    assert all(model.exists() for model in models)
    with pytest.raises(FileExistsError):
        service.prepare_trial(trial, tmp_path, "run")


@pytest.mark.parametrize("exact_base", [True, False])
def test_base_version_alias_preserves_exact_package_identity(tmp_path, monkeypatch, exact_base):
    service, selection, settings, _, _ = _fixture(tmp_path, monkeypatch)
    target = service.packages.verify().manifest["training_configuration"]["target"]
    target["model_version"] = "base-v1.0"
    if not exact_base:
        target["base_model_id"] = "sha256:" + "f" * 64

    preview = service.preview(selection, settings)

    assert ("package_anima_base_profile_mismatch" not in preview.issues) == exact_base
    assert "anima_runtime_not_qualified" in preview.issues
    assert not preview.ready


def test_settings_and_resource_stale_fail_closed(tmp_path, monkeypatch):
    service, selection, settings, package, models = _fixture(tmp_path, monkeypatch)
    with pytest.raises(anima.AnimaError, match="qualification trials"):
        anima.AnimaSettings(max_steps=21).validate_trial()
    anima.AnimaSettings(max_steps=500, timeout_seconds=3600).validate()
    changed = replace(selection, base_id="sha256:" + "f" * 64)
    assert not service.preview_trial(changed).ready
    models[0].write_bytes(b"changed")
    assert not service.preview_trial(selection).ready


@pytest.mark.parametrize("count,repeats,epochs,accumulation,per_epoch,total,old_total", [
    (2, 1, 10, 4, 1, 10, 5),
    (3, 2, 3, 4, 2, 6, 5),
])
def test_normal_steps_round_within_each_epoch_and_reject_old_aggregate(
        tmp_path, monkeypatch, count, repeats, epochs, accumulation,
        per_epoch, total, old_total):
    service, selection, _settings, _package, _models = _fixture(tmp_path, monkeypatch)
    manifest = service.packages.verify(selection.package_path).manifest
    manifest["counts"]["training"] = count
    manifest["training_configuration"]["weighting"].update(
        repeats=repeats, epochs=epochs)
    manifest["training_configuration"]["optimization_request"]["gradient_accumulation"] = accumulation
    assert anima.anima_optimizer_steps(count, repeats, epochs, 1, accumulation) == (
        per_epoch, total)
    assert old_total != total
    current = anima.AnimaSettings(max_steps=total, repeats=repeats,
        gradient_accumulation=accumulation)
    correct = service.preview(selection, current)
    assert "package_optimizer_steps_mismatch" not in correct.issues
    old = service.preview(selection, replace(current, max_steps=old_total))
    assert "package_optimizer_steps_mismatch" in old.issues


def test_worker_stages_only_training_pair_and_writes_exact_result(tmp_path, monkeypatch):
    package = tmp_path / "package"; package.mkdir()
    image = package / "images/training/abc.png"; image.parent.mkdir(parents=True)
    caption = package / "captions/training/abc.txt"; caption.parent.mkdir(parents=True)
    image.write_bytes(b"synthetic image bytes"); caption.write_bytes(b"anima synthetic\n")
    artifacts = [{"path": path.relative_to(package).as_posix(), "kind": kind,
        "size": path.stat().st_size, "sha256": sha256(path.read_bytes()).hexdigest()}
        for path, kind in ((image, "image"), (caption, "caption"))]
    manifest = {"package_fingerprint": "a" * 64,
        "package_plan": {"items": [{"role": "training", "artifact_id": "a" * 24,
            "image_path": artifacts[0]["path"], "caption_path": artifacts[1]["path"]},
            {"role": "holdout", "artifact_id": "b" * 24,
             "image_path": artifacts[0]["path"], "caption_path": artifacts[1]["path"]}]},
        "artifacts": artifacts}
    manifest_raw = json.dumps(manifest).encode()
    (package / "collectigen-training-manifest.json").write_bytes(manifest_raw)
    source = tmp_path / "source"; source.mkdir()
    script = source / "anima_train_network.py"; script.write_bytes(b"synthetic trainer")
    monkeypatch.setattr(worker, "SCRIPT_SHA", sha256(script.read_bytes()).hexdigest())
    site = tmp_path / "site-packages"; site.mkdir()
    work = tmp_path / "run/work"; work.mkdir(parents=True)
    contract = {"schema_version": 1, "kind": "collectigen_anima_dit_lora_trial",
        "source_revision": anima.SOURCE_REVISION, "output_name": worker.OUTPUT_NAME,
        "source": str(source), "site_packages": str(site),
        "package": {"path": str(package), "fingerprint": "a" * 64,
            "manifest_sha256": sha256(manifest_raw).hexdigest()},
        "resources": {role: {"path": str(tmp_path / (role + ".safetensors"))}
            for role in ("base", "qwen", "vae")},
        "settings": anima.AnimaSettings().payload()}
    contract_path = tmp_path / "contract.json"; contract_path.write_bytes(worker._canonical(contract))
    invoked = []
    def runner(selected_script, args):
        invoked.append((selected_script, args))
        safetensors(work / "output" / worker.OUTPUT_NAME)
    result = worker.execute(contract_path, work=work, trainer_runner=runner)
    assert result["output_id"].startswith("sha256:")
    assert invoked and "--network_train_unet_only" in invoked[0][1]
    assert not list((work / "dataset/images").glob("b*"))
    assert (work / "dataset/images" / ("a" * 24 + ".txt")).read_bytes() == caption.read_bytes()
    assert anima._verify_lora_tensors(work / "output" / worker.OUTPUT_NAME) == 2
    assert (work / "anima-worker-result.json").read_bytes() == worker._canonical(result)


@pytest.mark.parametrize("changed,nonfinite", [(False, False), (True, True)])
def test_result_scan_requires_finite_changed_dit_only_weights(tmp_path, changed, nonfinite):
    path = safetensors(tmp_path / "output.safetensors", changed=changed, nonfinite=nonfinite)
    with pytest.raises(anima.AnimaError, match="changed|nonfinite"):
        anima._verify_lora_tensors(path)
    assert anima._verify_lora_tensors(safetensors(path, changed=True, nonfinite=False)) == 2
    with pytest.raises(anima.AnimaError, match="DiT-only"):
        anima._verify_lora_tensors(safetensors(path, adapter=True))


def test_prepare_fixture_creates_canonical_synthetic_package_and_isolated_registry(tmp_path, monkeypatch):
    from core.model_resource_registry import inspect_model_resource
    from core.training_configuration import TrainingConfiguration
    from core.training_package import TrainingPackageService
    import tomllib
    caller_root = tmp_path / "caller"
    caller_root.mkdir()
    caller, selection, _, _, models = _fixture(caller_root, monkeypatch)
    for symbol, model in zip(("BASE_ID", "QWEN_ID", "VAE_ID"), models):
        monkeypatch.setattr(anima, symbol, inspect_model_resource(model).resource_id)
    root = tmp_path / "generated-fixture"
    options = SimpleNamespace(synthetic_root=root, registry=root / "model-registry.json",
        source=selection.source_path, environment=selection.environment_root,
        python_base=selection.python_base_root,
        base_model=models[0], qwen_model=models[1], vae_model=models[2], resolution=256)
    assert qualify_cli.prepare_fixture(options) == 0
    package = root / "package"
    result = TrainingPackageService().verify(package)
    assert result.valid
    assert result.manifest["training_configuration"]["target"]["model_family"] == "Anima"
    assert result.manifest["training_configuration"]["image_preparation"]["target_resolution"] == 256
    configuration = TrainingConfiguration.from_dict(result.manifest["training_configuration"])
    settings = replace(anima.AnimaSettings(), resolution=configuration.target_resolution,
        batch_size=configuration.batch_size, gradient_accumulation=configuration.gradient_accumulation,
        repeats=configuration.repeats, learning_rate=configuration.learning_rate, seed=configuration.seed)
    before = {path: path.read_bytes() for path in package.rglob("*") if path.is_file()}
    caller.packages = TrainingPackageService()
    selection = replace(selection, package_path=package, base_id=anima.BASE_ID,
        qwen_id=anima.QWEN_ID, vae_id=anima.VAE_ID)
    preview = caller.preview_trial(selection, settings)
    assert preview.ready, preview.issues
    prepared = caller.prepare_trial(preview, root, "canonical-handoff")
    contract = json.loads(prepared.contract_path.read_bytes())
    assert contract["package"] == {"path": str(package), "fingerprint": result.package_fingerprint,
        "manifest_sha256": sha256(before[package / "collectigen-training-manifest.json"]).hexdigest()}
    assert contract["settings"] == settings.payload()
    assert not prepared.plan.destination.exists()
    work = root / "stage-test" / "work"
    work.mkdir(parents=True)
    dataset = worker._stage_dataset(contract, work)
    assert tomllib.loads(dataset.read_text(encoding="utf-8")) == {"datasets": [{
        "resolution": configuration.target_resolution, "batch_size": configuration.batch_size,
        "subsets": [{"image_dir": str(work / "dataset/images"), "num_repeats": configuration.repeats,
                     "caption_extension": ".txt"}],
    }]}
    expected = {}
    for item in result.manifest["package_plan"]["items"]:
        if item["role"] == "training":
            for field in ("image_path", "caption_path"):
                source = Path(item[field])
                expected[item["artifact_id"] + source.suffix] = before[package / source]
    assert expected
    assert {path.name: path.read_bytes() for path in (work / "dataset/images").iterdir()} == expected
    arguments = worker._arguments(contract, work, dataset)
    for flag, value in (("--dataset_config", dataset), ("--pretrained_model_name_or_path", models[0]),
                        ("--qwen3", models[1]), ("--vae", models[2]), ("--seed", configuration.seed),
                        ("--learning_rate", configuration.learning_rate),
                        ("--train_batch_size", configuration.batch_size),
                        ("--gradient_accumulation_steps", configuration.gradient_accumulation)):
        assert arguments[arguments.index(flag) + 1] == str(value)
    assert "--network_train_unet_only" in arguments
    assert not list((work / "output").iterdir())
    assert {path: path.read_bytes() for path in package.rglob("*") if path.is_file()} == before
    caption = next(path for path in before if path.suffix == ".txt")
    raw = before[caption]
    caption.write_bytes(bytes([raw[0] ^ 1]) + raw[1:])
    assert "package_unavailable_or_changed" in caller.preview_trial(selection, settings).issues
    with pytest.raises(anima.AnimaError, match="changed or remains unqualified"):
        caller.prepare_trial(preview, root, "stale-handoff")
    assert not (root / ".stale-handoff.anima-preparation").exists()
    assert len(list((root / "source-images").glob("*.png"))) == 2
    assert all(model.exists() for model in models)
    with pytest.raises(FileExistsError):
        qualify_cli.prepare_fixture(options)


def test_two_step_trial_receipt_replays_exact_output_and_blocks_tamper(tmp_path, monkeypatch):
    from core.model_resource_registry import inspect_model_resource
    service, selection, _settings, _package, _models = _fixture(tmp_path, monkeypatch)
    helper = tmp_path / "curated-helper.py"; helper.write_bytes(b"synthetic helper v1")
    monkeypatch.setattr(anima, "QUALIFICATION_CODE",
        {**anima.QUALIFICATION_CODE, "synthetic_helper": helper})
    qualification_path = tmp_path / "qualification.json"
    evidence_path = tmp_path / "native-evidence.json"
    monkeypatch.setattr(anima, "DEFAULT_QUALIFICATION", qualification_path)
    monkeypatch.setattr(anima, "DEFAULT_NATIVE_EVIDENCE", evidence_path)
    settings = anima.AnimaSettings(max_steps=2)
    prepared = service.prepare_trial(service.preview_trial(selection, settings), tmp_path, "trial")
    work = prepared.plan.destination / "work" / "output"
    work.mkdir(parents=True)
    output = safetensors(work / anima.OUTPUT_NAME)
    raw_contract = prepared.contract_path.read_bytes()
    worker_receipt = {"schema_version": 1, "kind": "anima_worker_result",
        "contract_sha256": sha256(raw_contract).hexdigest(), "output_name": anima.OUTPUT_NAME,
        "output_id": inspect_model_resource(output).resource_id,
        "output_bytes": output.stat().st_size, "max_steps": settings.max_steps}
    (work.parent / "anima-worker-result.json").write_bytes(_bytes(worker_receipt))
    outcome = TrainingProcessResult("exited_unverified", prepared.plan.destination,
        "synthetic process receipt", 0, True, "a" * 64)
    monkeypatch.setattr(anima, "_process_evidence",
        lambda _plan, result: ([], result.journal_tip, ["c" * 64] * 3))
    verified = service.verify_result(prepared, outcome)
    trial_path = service.record_trial(verified, tmp_path / "trial-evidence.json")
    assert service.verify_trial(trial_path).output_id == verified.output_id
    helper.write_bytes(b"synthetic helper changed")
    with pytest.raises(anima.AnimaError, match="did not pin"):
        service.qualify(trial_path, qualification_path)
    helper.write_bytes(b"synthetic helper v1")
    qual_path = service.qualify(trial_path, qualification_path)
    assert service._read_qualification(qual_path,
        anima._qualification_binding(prepared.preview.runtime_fingerprint))
    assert service.preview(selection, settings, qualification_path=qual_path).ready
    assert str(tmp_path).encode() not in qual_path.read_bytes()
    assert str(tmp_path).encode() not in evidence_path.read_bytes()
    with pytest.raises(anima.AnimaError, match="curated"):
        service._read_qualification(trial_path,
            anima._qualification_binding(prepared.preview.runtime_fingerprint))
    output.write_bytes(b"tampered")
    with pytest.raises(anima.AnimaError):
        service.verify_trial(trial_path)
    # Ordinary admission uses reviewed aggregate evidence, not developer fixture paths.
    assert service._read_qualification(qual_path,
        anima._qualification_binding(prepared.preview.runtime_fingerprint))
    assert service.preview(selection, settings, qualification_path=qual_path).ready
    original = evidence_path.read_bytes()
    evidence_path.write_bytes(b"changed")
    with pytest.raises(anima.AnimaError):
        service._read_qualification(qual_path,
            anima._qualification_binding(prepared.preview.runtime_fingerprint))
    assert not service.preview(selection, settings, qualification_path=qual_path).ready
    evidence_path.write_bytes(original)
    helper.write_bytes(b"synthetic helper v2")
    with pytest.raises(anima.AnimaError):
        service._read_qualification(qual_path,
            anima._qualification_binding(prepared.preview.runtime_fingerprint))
    assert not service.preview(selection, settings, qualification_path=qual_path).ready


def test_prepare_selection_uses_setup_paths_and_owned_inventory_receipts(tmp_path):
    source = tmp_path / "source"; source.mkdir()
    env = tmp_path / "environment"; (env / "Scripts").mkdir(parents=True)
    (env / "Scripts/python.exe").write_bytes(b"synthetic executable")
    base = tmp_path / "base"; base.mkdir()
    (base / "python.exe").write_bytes(b"synthetic base")
    output = tmp_path / "runs"; output.mkdir()
    package = tmp_path / "package"; package.mkdir()
    request = {"source_root": str(source), "environment_root": str(env),
        "python_base_root": str(base), "python": str(env / "Scripts/python.exe"),
        "output_root": str(output)}
    selected = anima.AnimaTrainingService.prepare_selection(package, request,
        output / ".anima-selection-one")
    assert selected.environment_inventory.parent == output / ".anima-selection-one"
    SoftwareInventoryService().verify(env, selected.environment_inventory)
    SoftwareInventoryService().verify(base, selected.python_base_inventory)
    with pytest.raises(FileExistsError):
        anima.AnimaTrainingService.prepare_selection(package, request,
            output / ".anima-selection-one")
    with pytest.raises(anima.AnimaError, match="interpreter"):
        anima.AnimaTrainingService.prepare_selection(package,
            {**request, "python": str(base / "python.exe")}, output / ".anima-selection-two")


def test_normal_review_reopens_prepared_and_interrupted_journal_without_restart(tmp_path, monkeypatch):
    service, selection, settings, _package, _models = _fixture(tmp_path, monkeypatch)
    trial_preview = service.preview_trial(selection, settings)
    normal_preview = replace(trial_preview, mode="normal")
    monkeypatch.setattr(service, "preview", lambda *_args, **_kwargs: normal_preview)
    prepared = service.prepare(normal_preview, tmp_path, "ordinary")
    review_path = prepared.preparation_root / "anima-review.json"
    reopened, outcome, qualification = service.open_review(review_path)
    assert reopened == prepared and outcome is None
    assert qualification == anima.DEFAULT_QUALIFICATION
    destination = prepared.plan.destination
    destination.mkdir(); (destination / "events").mkdir()
    journal = TrainingRunJournal(destination)
    receipt = service.process._receipt(prepared.plan)
    journal.append("reserved", {"plan": receipt, "fingerprint": sha256(_bytes(receipt)).hexdigest()}, "")
    reopened, outcome, _qualification = service.open_review(review_path)
    assert reopened == prepared and outcome.status == "recovery_required"
    assert outcome.journal_tip and not outcome.tree_stopped
    contract = prepared.contract_path
    contract.write_bytes(b"changed")
    with pytest.raises(anima.AnimaError, match="retained Anima review"):
        service.open_review(review_path)
