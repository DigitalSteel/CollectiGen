from dataclasses import replace
import hashlib
import json
from pathlib import Path

import pytest

from core import training_setup_selection as selection
from core.trainer_environment import (
    TrainerEnvironmentService, TrainerHealth, TrainerProfile,
)
from core.training_file_inventory import SoftwareInventoryService
from core.training_tokenizer_files import files_identity, read_slot


def _profile(files_root: Path, *, profile_id="synthetic-sdxl") -> TrainerProfile:
    rows = []
    for name, role in (
        ("python/python.exe", "python"),
        ("source/train_network.py", "trainer"),
        ("environment/site.py", "dependency"),
    ):
        raw = (files_root / name).read_bytes()
        rows.append({"path": name, "size_bytes": len(raw),
            "sha256": hashlib.sha256(raw).hexdigest(), "role": role,
            "source_url": "https://example.invalid/" + name,
            "license": "Synthetic fixture"})
    return TrainerProfile.from_dict({"schema_version": 1, "profile_id": profile_id,
        "python": {"version": "3.11.9", "executable": "python/python.exe",
            "source_url": "https://example.invalid/python.zip", "source_sha256": "1" * 64,
            "license": "Synthetic fixture"},
        "trainer": {"name": "sd-scripts", "revision": "2" * 40,
            "source_url": "https://example.invalid/sd-scripts.zip", "source_sha256": "3" * 64,
            "license": "Synthetic fixture"},
        "backend": {"name": "pytorch", "version": "2.7.0", "platform": "windows-x86_64"},
        "files": rows})


def _software_tree(root: Path) -> Path:
    for name, raw in (
        ("python/python.exe", b"synthetic interpreter"),
        ("source/train_network.py", b"synthetic trainer"),
        ("environment/site.py", b"synthetic package"),
    ):
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
    return root


def _tokenizers(root: Path) -> tuple[str, str]:
    for role, name in enumerate(("tokenizer", "tokenizer_2"), 1):
        folder = root / name
        folder.mkdir(parents=True)
        (folder / "vocab.json").write_text(json.dumps({f"token-{role}": 0}), encoding="utf-8")
        (folder / "merges.txt").write_text("#version: 0.2\na b\n", encoding="utf-8")
        (folder / "tokenizer_config.json").write_text("{}", encoding="utf-8")
        (folder / "special_tokens_map.json").write_text("{}", encoding="utf-8")
    return tuple(files_identity(read_slot(root / name)) for name in ("tokenizer", "tokenizer_2"))


@pytest.fixture
def managed(tmp_path):
    supplied = _software_tree(tmp_path / "supplied")
    profile = _profile(supplied)
    environment = TrainerEnvironmentService(tmp_path / "managed", profile,
        health_probe=lambda _root, _profile: TrainerHealth(True, "Synthetic health only."))
    generation = environment.install(supplied, activate=True)
    tokenizers = tmp_path / "tokenizers"
    identities = _tokenizers(tokenizers)
    output = tmp_path / "output"
    output.mkdir()
    store = selection.TrainingSetupSelectionService(tmp_path / "state" / "training-selection.json")
    return store, environment, profile, generation, tokenizers, identities, output


def _inventory(root: Path, destination: Path) -> selection.SoftwareInventoryBinding:
    inventory = SoftwareInventoryService().capture(root)
    destination.parent.mkdir(parents=True, exist_ok=True)
    SoftwareInventoryService.save(inventory, destination)
    return selection.inventory_binding(root, destination)


@pytest.fixture
def existing(tmp_path):
    source = tmp_path / "existing-source"
    environment = tmp_path / "existing-environment"
    python_base = tmp_path / "existing-python"
    source.mkdir(); environment.mkdir(); python_base.mkdir()
    (source / "train_network.py").write_bytes(b"trainer")
    (environment / "site.py").write_bytes(b"package")
    python = python_base / "python.exe"
    python.write_bytes(b"interpreter")
    profile_tree = _software_tree(tmp_path / "profile-tree")
    profile = _profile(profile_tree)
    manifests = tmp_path / "inventories"
    bindings = (
        _inventory(source, manifests / "source.json"),
        _inventory(environment, manifests / "environment.json"),
        _inventory(python_base, manifests / "python.json"),
    )
    tokenizers = tmp_path / "tokenizers"
    identities = _tokenizers(tokenizers)
    output = tmp_path / "output"
    output.mkdir()
    store = selection.TrainingSetupSelectionService(tmp_path / "state" / "training-selection.json")
    return store, profile, bindings, python, tokenizers, identities, output


def test_constructor_performs_no_io(tmp_path):
    path = tmp_path / "missing" / "training-selection.json"
    store = selection.TrainingSetupSelectionService(path)
    assert store.path == path.absolute()
    assert not path.parent.exists()


def test_managed_selection_round_trip_projects_exact_workflow_request(managed):
    store, environment, profile, generation, tokenizers, identities, output = managed
    chosen = store.prepare_managed(environment, profile, generation.generation_id,
        tokenizers, output)
    assert chosen.tokenizer_identities == identities
    revision = store.save(chosen, selection.ABSENT_REVISION)
    restored, current = store.snapshot()
    assert restored == chosen and current == revision

    resolved = store.resolve(profile, "portrait-lora-01", managed_environment=environment)
    software = generation.software_root
    assert resolved.selection_revision == revision
    assert resolved.request() == {
        "source_root": str(software / "source"),
        "environment_root": str(software / "environment"),
        "python_base_root": str(software / "python"),
        "python": str(software / "python/python.exe"),
        "tokenizers_root": str(tokenizers),
        "output_root": str(output),
        "run_name": "portrait-lora-01",
        "checkpoint_interval": 0,
    }


def test_existing_selection_rechecks_inventories_and_interpreter_membership(existing):
    store, profile, bindings, python, tokenizers, identities, output = existing
    chosen = store.prepare_existing(profile, *bindings, python, tokenizers, output)
    assert chosen.tokenizer_identities == identities
    store.save(chosen, selection.ABSENT_REVISION)
    resolved = store.resolve(profile, "existing-run", checkpoint_interval=17)
    assert resolved.request() == {
        "source_root": bindings[0].root,
        "environment_root": bindings[1].root,
        "python_base_root": bindings[2].root,
        "python": str(python),
        "tokenizers_root": str(tokenizers),
        "output_root": str(output),
        "run_name": "existing-run",
        "checkpoint_interval": 17,
    }


def test_existing_interpreter_must_belong_to_environment_or_python_base(existing):
    store, profile, bindings, _python, tokenizers, _identities, output = existing
    with pytest.raises(selection.TrainingSetupSelectionError, match="Python executable"):
        store.prepare_existing(profile, *bindings, Path(bindings[0].root) / "train_network.py",
            tokenizers, output)


def test_wrong_profile_or_generation_cannot_resolve_managed(managed):
    store, environment, profile, generation, tokenizers, _identities, output = managed
    chosen = store.prepare_managed(environment, profile, generation.generation_id,
        tokenizers, output)
    store.save(chosen, selection.ABSENT_REVISION)
    other_profile = TrainerProfile.from_dict({**profile.payload(), "profile_id": "other-profile"})
    with pytest.raises(selection.TrainingSetupSelectionError, match="profile changed"):
        store.resolve(other_profile, "run", managed_environment=environment)

    altered = replace(chosen, managed=replace(chosen.managed, generation_id="0" * 32))
    _, revision = store.snapshot()
    store.save(altered, revision)
    with pytest.raises(selection.TrainingSetupSelectionError, match="generation"):
        store.resolve(profile, "run", managed_environment=environment)


def test_changed_existing_inventory_is_not_a_prefill(existing):
    store, profile, bindings, python, tokenizers, _identities, output = existing
    chosen = store.prepare_existing(profile, *bindings, python, tokenizers, output)
    store.save(chosen, selection.ABSENT_REVISION)
    (Path(bindings[1].root) / "site.py").write_bytes(b"changed package")
    with pytest.raises(selection.TrainingSetupSelectionError, match="inventory|software"):
        store.resolve(profile, "run")


def test_changed_tokenizer_is_not_a_prefill(managed):
    store, environment, profile, generation, tokenizers, _identities, output = managed
    chosen = store.prepare_managed(environment, profile, generation.generation_id,
        tokenizers, output)
    store.save(chosen, selection.ABSENT_REVISION)
    (tokenizers / "tokenizer/vocab.json").write_text('{"replacement":0}', encoding="utf-8")
    with pytest.raises(selection.TrainingSetupSelectionError, match="tokenizer"):
        store.resolve(profile, "run", managed_environment=environment)


def test_replaced_output_directory_is_not_a_prefill(managed):
    store, environment, profile, generation, tokenizers, _identities, output = managed
    chosen = store.prepare_managed(environment, profile, generation.generation_id,
        tokenizers, output)
    store.save(chosen, selection.ABSENT_REVISION)
    output.rmdir()
    output.mkdir()
    with pytest.raises(selection.TrainingSetupSelectionError, match="output location changed"):
        store.resolve(profile, "run", managed_environment=environment)


def test_output_preference_survives_ordinary_child_changes(managed):
    store, environment, profile, generation, tokenizers, _identities, output = managed
    chosen = store.prepare_managed(environment, profile, generation.generation_id,
        tokenizers, output)
    store.save(chosen, selection.ABSENT_REVISION)
    (output / "another-existing-run").mkdir()
    assert store.resolve(profile, "new-run", managed_environment=environment).output_root == str(output)


def test_stale_save_cannot_replace_newer_selection(managed, tmp_path):
    store, environment, profile, generation, tokenizers, _identities, output = managed
    first = store.prepare_managed(environment, profile, generation.generation_id,
        tokenizers, output)
    other_output = tmp_path / "other-output"
    other_output.mkdir()
    second = store.prepare_managed(environment, profile, generation.generation_id,
        tokenizers, other_output)
    store.save(first, selection.ABSENT_REVISION)
    with pytest.raises(selection.TrainingSetupSelectionError, match="changed after review"):
        store.save(second, selection.ABSENT_REVISION)


def test_retained_recovery_history_has_an_exact_bound(managed, tmp_path, monkeypatch):
    store, environment, profile, generation, tokenizers, _identities, output = managed
    first = store.prepare_managed(environment, profile, generation.generation_id,
        tokenizers, output)
    revision = store.save(first, selection.ABSENT_REVISION)
    other_output = tmp_path / "other-output"
    other_output.mkdir()
    second = store.prepare_managed(environment, profile, generation.generation_id,
        tokenizers, other_output)
    monkeypatch.setattr(selection, "MAX_RECOVERY_RECORDS", 1)
    with pytest.raises(selection.TrainingSetupSelectionError, match="history is full"):
        store.save(second, revision)
    assert store.snapshot() == (first, revision)
    assert len(list(store.recovery_root.iterdir())) == 1
    assert not store.pending.exists()


def test_last_recovery_slot_is_available_and_full_history_keeps_noop_saves(managed, tmp_path, monkeypatch):
    store, environment, profile, generation, tokenizers, _identities, output = managed
    first = store.prepare_managed(environment, profile, generation.generation_id,
        tokenizers, output)
    other_output = tmp_path / "other-output"
    other_output.mkdir()
    second = replace(first, output_root=str(other_output),
                     output_root_identity=selection._directory_identity(other_output))
    monkeypatch.setattr(selection, "MAX_RECOVERY_RECORDS", 2)
    first_revision = store.save(first, selection.ABSENT_REVISION)
    second_revision = store.save(second, first_revision)
    assert len(list(store.recovery_root.iterdir())) == 2
    assert store.save(second, second_revision) == second_revision
    with pytest.raises(selection.TrainingSetupSelectionError, match="history is full"):
        store.save(first, second_revision)
    assert store.snapshot() == (second, second_revision)
    assert len(list(store.recovery_root.iterdir())) == 2
    assert not store.pending.exists()


def test_existing_resolution_rechecks_selection_after_all_inventories(existing, tmp_path, monkeypatch):
    store, profile, bindings, python, tokenizers, _identities, output = existing
    chosen = store.prepare_existing(profile, *bindings, python, tokenizers, output)
    revision = store.save(chosen, selection.ABSENT_REVISION)
    other_output = tmp_path / "replacement-output"
    other_output.mkdir()
    replacement = replace(chosen, output_root=str(other_output),
                          output_root_identity=selection._directory_identity(other_output))
    writer = selection.TrainingSetupSelectionService(store.path)
    verify = selection._verify_binding
    checked = []
    def replace_after_last_inventory(binding, **kwargs):
        result = verify(binding, **kwargs)
        checked.append(binding)
        if len(checked) == len(bindings):
            writer.save(replacement, revision)
        return result
    monkeypatch.setattr(selection, "_verify_binding", replace_after_last_inventory)
    with pytest.raises(selection.TrainingSetupSelectionError, match="selection changed during verification"):
        store.resolve(profile, "run")
    assert tuple(checked) == bindings
    restored, current = writer.snapshot()
    assert restored == replacement and current != revision
    assert not store.pending.exists()


def test_managed_resolution_rechecks_selection_after_generation_verification(managed, tmp_path, monkeypatch):
    store, environment, profile, generation, tokenizers, _identities, output = managed
    chosen = store.prepare_managed(environment, profile, generation.generation_id,
        tokenizers, output)
    revision = store.save(chosen, selection.ABSENT_REVISION)
    other_output = tmp_path / "replacement-output"
    other_output.mkdir()
    replacement = replace(chosen, output_root=str(other_output),
                          output_root_identity=selection._directory_identity(other_output))
    writer = selection.TrainingSetupSelectionService(store.path)
    verify = environment.verify_generation
    checked = []
    def replace_after_generation(*args, **kwargs):
        result = verify(*args, **kwargs)
        checked.append(result.generation_id)
        writer.save(replacement, revision)
        return result
    monkeypatch.setattr(environment, "verify_generation", replace_after_generation)
    with pytest.raises(selection.TrainingSetupSelectionError, match="selection changed during verification"):
        store.resolve(profile, "run", managed_environment=environment)
    assert checked == [generation.generation_id]
    restored, current = writer.snapshot()
    assert restored == replacement and current != revision


def test_pending_save_during_inventory_verification_cannot_return_unchanged_revision(existing, tmp_path, monkeypatch):
    store, profile, bindings, python, tokenizers, _identities, output = existing
    chosen = store.prepare_existing(profile, *bindings, python, tokenizers, output)
    revision = store.save(chosen, selection.ABSENT_REVISION)
    original_bytes = store.path.read_bytes()
    other_output = tmp_path / "replacement-output"
    other_output.mkdir()
    replacement = replace(chosen, output_root=str(other_output),
                          output_root_identity=selection._directory_identity(other_output))
    writer = selection.TrainingSetupSelectionService(store.path)
    publish = selection.atomic_verified_bytes
    def interrupt_publication(path, raw, *, label):
        if Path(path) == store.path:
            raise OSError("synthetic interrupted selection update")
        return publish(path, raw, label=label)
    verify = selection._verify_binding
    checked = []
    def leave_pending_after_last_inventory(binding, **kwargs):
        result = verify(binding, **kwargs)
        checked.append(binding)
        if len(checked) == len(bindings):
            with pytest.raises(OSError, match="synthetic interrupted selection update"):
                writer.save(replacement, revision)
        return result
    monkeypatch.setattr(selection, "atomic_verified_bytes", interrupt_publication)
    monkeypatch.setattr(selection, "_verify_binding", leave_pending_after_last_inventory)
    with pytest.raises(selection.TrainingSetupSelectionRecoveryRequired, match="needs recovery"):
        store.resolve(profile, "run")
    assert tuple(checked) == bindings
    assert store.path.read_bytes() == original_bytes
    assert store.pending.exists()
    monkeypatch.setattr(selection, "atomic_verified_bytes", publish)
    recovered = writer.recover()
    assert writer.snapshot() == (replacement, recovered)


def test_interrupted_publication_retains_exact_forward_recovery(managed, monkeypatch):
    store, environment, profile, generation, tokenizers, _identities, output = managed
    chosen = store.prepare_managed(environment, profile, generation.generation_id,
        tokenizers, output)
    original = selection.atomic_verified_bytes
    failed = False
    def interrupted(path, raw, *, label):
        nonlocal failed
        if Path(path) == store.path and not failed:
            failed = True
            raise OSError("synthetic interruption")
        return original(path, raw, label=label)
    monkeypatch.setattr(selection, "atomic_verified_bytes", interrupted)
    with pytest.raises(OSError, match="synthetic interruption"):
        store.save(chosen, selection.ABSENT_REVISION)
    with pytest.raises(selection.TrainingSetupSelectionRecoveryRequired):
        store.snapshot()

    monkeypatch.setattr(selection, "atomic_verified_bytes", original)
    revision = store.recover()
    restored, current = store.snapshot()
    assert restored == chosen and current == revision
    assert any(path.name == "receipt.json" for path in store.recovery_root.glob("*/receipt.json"))


def test_tampered_recovery_evidence_cannot_publish(managed, monkeypatch):
    store, environment, profile, generation, tokenizers, _identities, output = managed
    chosen = store.prepare_managed(environment, profile, generation.generation_id,
        tokenizers, output)
    original = selection.atomic_verified_bytes
    def interrupted(path, raw, *, label):
        if Path(path) == store.path:
            raise OSError("synthetic interruption")
        return original(path, raw, label=label)
    monkeypatch.setattr(selection, "atomic_verified_bytes", interrupted)
    with pytest.raises(OSError):
        store.save(chosen, selection.ABSENT_REVISION)
    proposal = next(store.recovery_root.glob("*/after.json"))
    proposal.write_bytes(proposal.read_bytes() + b" ")
    monkeypatch.setattr(selection, "atomic_verified_bytes", original)
    with pytest.raises(selection.TrainingSetupSelectionRecoveryRequired, match="evidence changed"):
        store.recover()


def test_record_output_path_tamper_is_detected_during_resolution(managed):
    store, environment, profile, generation, tokenizers, _identities, output = managed
    chosen = store.prepare_managed(environment, profile, generation.generation_id,
        tokenizers, output)
    store.save(chosen, selection.ABSENT_REVISION)
    other = output.parent / "other"
    other.mkdir()
    payload = chosen.payload()
    payload["output"]["root"] = str(other)
    store.path.write_bytes(selection._canonical(payload))
    with pytest.raises(selection.TrainingSetupSelectionError, match="output location changed"):
        store.resolve(profile, "run", managed_environment=environment)


def test_invalid_run_control_never_rechecks_managed_software(managed, monkeypatch):
    store, environment, profile, generation, tokenizers, _identities, output = managed
    chosen = store.prepare_managed(environment, profile, generation.generation_id,
        tokenizers, output)
    store.save(chosen, selection.ABSENT_REVISION)
    monkeypatch.setattr(environment, "verify_generation",
        lambda *_args, **_kwargs: pytest.fail("managed software should not be read"))
    with pytest.raises(selection.TrainingSetupSelectionError, match="run name"):
        store.resolve(profile, "", managed_environment=environment)


def test_resolution_is_explicitly_cancellable(existing):
    store, profile, bindings, python, tokenizers, _identities, output = existing
    chosen = store.prepare_existing(profile, *bindings, python, tokenizers, output)
    store.save(chosen, selection.ABSENT_REVISION)
    with pytest.raises(InterruptedError, match="cancelled"):
        store.resolve(profile, "run", should_cancel=lambda: True)
