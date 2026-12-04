"""Saved Setup prefills from generated software; no native trainer execution."""
from dataclasses import replace
import os
from pathlib import Path
import re
from threading import Event
from types import SimpleNamespace

import pytest

from core import training_setup_resources as resources
from core import training_setup_selection as selection
from core.training_file_inventory import SoftwareInventoryService, canonical
from test_training_setup_selection import existing, managed


REQUEST_FIELDS = {'source_root', 'environment_root', 'python_base_root', 'python',
                  'tokenizers_root', 'output_root', 'run_name', 'checkpoint_interval'}


def resolver_for(tmp_path, store, profile):
    path = tmp_path / 'reviewed-runtime-profile.json'
    path.write_bytes(canonical(profile.payload()))
    return resources.SavedTrainingSetupResolver(store.path, profile_path=path)


def save_existing(fixture):
    store, profile, bindings, python, tokenizers, _identities, output = fixture
    chosen = store.prepare_existing(profile, *bindings, python, tokenizers, output)
    revision = store.save(chosen, selection.ABSENT_REVISION)
    return chosen, revision


def save_managed(fixture):
    store, environment, profile, generation, tokenizers, _identities, output = fixture
    chosen = store.prepare_managed(environment, profile, generation.generation_id,
                                   tokenizers, output)
    revision = store.save(chosen, selection.ABSENT_REVISION)
    return chosen, revision


@pytest.mark.parametrize("protected_input", ["tokenizers", "inventory", "output"])
def test_protected_trainer_input_is_refused_before_resource_reads(
        existing, tmp_path, monkeypatch, protected_input):
    store, profile, *_ = existing
    chosen, _ = save_existing(existing)
    protected = {
        "tokenizers": chosen.tokenizers_root,
        "inventory": chosen.existing.source.manifest,
        "output": chosen.output_root,
    }[protected_input]
    resolver = resolver_for(tmp_path, store, profile)
    before = store.path.read_bytes()

    def unexpected_read(*args, **kwargs):
        pytest.fail("Setup read a trainer input before checking protected paths")

    monkeypatch.setattr(selection, "_tokenizer_identities", unexpected_read)
    monkeypatch.setattr(selection, "_verify_binding", unexpected_read)
    with pytest.raises(selection.TrainingSetupSelectionError, match="outside protected"):
        resolver(protected_roots=(protected,))

    assert store.path.read_bytes() == before


def test_constructor_does_not_read_create_or_scan_files(tmp_path, monkeypatch):
    selected = tmp_path / 'uncreated-state' / 'selection.json'
    profile = tmp_path / 'uncreated-profile' / 'runtime.json'
    def forbidden(*_args, **_kwargs):
        pytest.fail('Resolver construction attempted filesystem I/O')
    with monkeypatch.context() as guarded:
        for name in ('open', 'stat', 'read_bytes', 'read_text', 'mkdir'):
            guarded.setattr(Path, name, forbidden)
        guarded.setattr(os, 'open', forbidden)
        guarded.setattr(os, 'scandir', forbidden)
        resolver = resources.SavedTrainingSetupResolver(selected, profile_path=profile)
    assert resolver.selection.path == selected
    assert resolver.profile_path == profile
    assert not selected.parent.exists() and not profile.parent.exists()


def test_real_managed_resolution_returns_only_exact_editable_request(managed, tmp_path):
    store, _environment, profile, generation, tokenizers, _identities, output = managed
    chosen, revision = save_managed(managed)
    resolver = resolver_for(tmp_path, store, profile)
    request = resolver()
    software = generation.software_root
    assert set(request) == REQUEST_FIELDS
    assert request == {
        'source_root': str(software / 'source'),
        'environment_root': str(software / 'environment'),
        'python_base_root': str(software / 'python'),
        'python': str(software / 'python/python.exe'),
        'tokenizers_root': str(tokenizers), 'output_root': str(output),
        'run_name': request['run_name'], 'checkpoint_interval': 0,
    }
    assert re.fullmatch(r'sdxl-lora-[0-9a-f]{8}', request['run_name'])
    assert store.snapshot() == (chosen, revision)
    assert list(output.iterdir()) == []


def test_real_existing_resolution_preserves_explicit_separate_roots(existing, tmp_path):
    store, profile, bindings, python, tokenizers, _identities, output = existing
    chosen, revision = save_existing(existing)
    resolver = resolver_for(tmp_path, store, profile)
    request = resolver()
    assert set(request) == REQUEST_FIELDS
    assert request == {
        'source_root': bindings[0].root, 'environment_root': bindings[1].root,
        'python_base_root': bindings[2].root, 'python': str(python),
        'tokenizers_root': str(tokenizers), 'output_root': str(output),
        'run_name': request['run_name'], 'checkpoint_interval': 0,
    }
    assert store.snapshot() == (chosen, revision)
    assert list(output.iterdir()) == []


def test_each_resolution_proposes_a_new_safe_name_without_saving_edits(existing, tmp_path, monkeypatch):
    store, profile, *_rest = existing
    chosen, revision = save_existing(existing)
    resolver = resolver_for(tmp_path, store, profile)
    ids = iter(('12345678' + 'a' * 24, 'abcdef12' + 'b' * 24))
    monkeypatch.setattr(resources, 'uuid4', lambda: SimpleNamespace(hex=next(ids)))
    first, second = resolver(), resolver()
    assert first['run_name'] == 'sdxl-lora-12345678'
    assert second['run_name'] == 'sdxl-lora-abcdef12'
    first['run_name'] = 'my-reviewed-portrait-run'
    first['checkpoint_interval'] = 17
    assert second['checkpoint_interval'] == 0
    assert store.snapshot() == (chosen, revision)
    assert not (Path(second['output_root']) / second['run_name']).exists()


@pytest.mark.parametrize('raw', [None, b'{', b'{}', b'[]', b'{"schema_version":1,"schema_version":1}'])
def test_missing_or_malformed_profile_holds_before_reading_selection(tmp_path, monkeypatch, raw):
    path = tmp_path / 'profile.json'
    if raw is not None:
        path.write_bytes(raw)
    resolver = resources.SavedTrainingSetupResolver(tmp_path / 'selection.json', profile_path=path)
    monkeypatch.setattr(resolver.selection, 'snapshot',
        lambda: pytest.fail('Selection must not be read before the reviewed profile gate'))
    with pytest.raises(selection.TrainingSetupSelectionError, match='reviewed trainer runtime profile is unavailable'):
        resolver()
    assert not resolver.selection.path.exists()


def test_valid_profile_without_saved_choice_requests_setup(existing, tmp_path, monkeypatch):
    store, profile, *_rest = existing
    resolver = resolver_for(tmp_path, store, profile)
    monkeypatch.setattr(resolver.selection, 'resolve',
        lambda *_args, **_kwargs: pytest.fail('An absent selection cannot be resolved'))
    with pytest.raises(selection.TrainingSetupSelectionError, match='Choose a trainer and local resources in Setup first'):
        resolver()
    assert not store.path.exists()


def test_initial_cancellation_precedes_profile_or_selection_reads(tmp_path, monkeypatch):
    resolver = resources.SavedTrainingSetupResolver(tmp_path / 'selection.json',
        profile_path=tmp_path / 'profile.json')
    monkeypatch.setattr(resources, '_read_json',
        lambda *_args: pytest.fail('Cancelled resolution must not open the profile'))
    monkeypatch.setattr(resolver.selection, 'snapshot',
        lambda: pytest.fail('Cancelled resolution must not open the selection'))
    with pytest.raises(InterruptedError, match='cancelled'):
        resolver(should_cancel=lambda: True)
    assert not resolver.selection.path.exists()


def test_progress_and_cancellation_reach_real_inventory_verification(existing, tmp_path, monkeypatch):
    store, profile, bindings, *_rest = existing
    save_existing(existing)
    resolver = resolver_for(tmp_path, store, profile)
    cancel = Event().is_set
    observed = []
    def progress(completed, total, message):
        observed.append((completed, total, message))
    capture = SoftwareInventoryService.capture
    roots = []
    def checking(service, root, *, should_cancel=None, progress=None, **kwargs):
        assert should_cancel is cancel
        assert progress is not None
        roots.append(str(root))
        # A tiny real inventory may complete before its throttled progress tick.
        progress(len(roots), 3, 'Synthetic inventory observation')
        return capture(service, root, should_cancel=should_cancel, progress=progress, **kwargs)
    monkeypatch.setattr(SoftwareInventoryService, 'capture', checking)
    request = resolver(should_cancel=cancel, progress=progress)
    assert roots == [binding.root for binding in bindings]
    assert [row for row in observed if row[2] == 'Synthetic inventory observation'] == [
        (number, 3, 'Synthetic inventory observation') for number in (1, 2, 3)]
    assert set(request) == REQUEST_FIELDS


def test_cancellation_during_inventory_returns_no_prefill_or_saved_change(existing, tmp_path, monkeypatch):
    store, profile, *_rest = existing
    chosen, revision = save_existing(existing)
    resolver = resolver_for(tmp_path, store, profile)
    cancelled = Event()
    capture = SoftwareInventoryService.capture
    roots = []
    def cancel_during_check(service, root, *, should_cancel=None, progress=None, **kwargs):
        roots.append(str(root))
        progress(0, 1, 'Synthetic cancellation point')
        return capture(service, root, should_cancel=should_cancel, progress=progress, **kwargs)
    monkeypatch.setattr(SoftwareInventoryService, 'capture', cancel_during_check)
    with pytest.raises(InterruptedError, match='cancelled'):
        resolver(should_cancel=cancelled.is_set, progress=lambda *_args: cancelled.set())
    assert len(roots) == 1
    assert store.snapshot() == (chosen, revision)


def test_changed_existing_source_is_not_returned_as_saved_setup(existing, tmp_path):
    store, profile, bindings, *_rest = existing
    chosen, revision = save_existing(existing)
    resolver = resolver_for(tmp_path, store, profile)
    (Path(bindings[0].root) / 'train_network.py').write_bytes(b'changed generated source')
    with pytest.raises(selection.TrainingSetupSelectionError, match='software|inventory'):
        resolver()
    assert store.snapshot() == (chosen, revision)


def test_changed_managed_source_is_not_returned_as_saved_setup(managed, tmp_path):
    store, _environment, profile, generation, *_rest = managed
    chosen, revision = save_managed(managed)
    resolver = resolver_for(tmp_path, store, profile)
    (generation.software_root / 'source/train_network.py').write_bytes(b'changed generated source')
    with pytest.raises(selection.TrainingSetupSelectionError, match='generation is unavailable or changed'):
        resolver()
    assert store.snapshot() == (chosen, revision)


def test_valid_replacement_profile_must_match_the_saved_selection(existing, tmp_path, monkeypatch):
    store, profile, *_rest = existing
    save_existing(existing)
    resolver = resolver_for(tmp_path, store, profile)
    changed = {**profile.payload(), 'profile_id': 'different-reviewed-profile'}
    resolver.profile_path.write_bytes(canonical(changed))
    monkeypatch.setattr(SoftwareInventoryService, 'capture',
        lambda *_args, **_kwargs: pytest.fail('Mismatched profiles must hold before software verification'))
    with pytest.raises(selection.TrainingSetupSelectionError, match='profile changed'):
        resolver()


def test_saved_selection_drift_during_verification_cannot_return_old_prefill(existing, tmp_path, monkeypatch):
    store, profile, bindings, *_rest = existing
    chosen, revision = save_existing(existing)
    resolver = resolver_for(tmp_path, store, profile)
    other_output = tmp_path / 'new-output-choice'
    other_output.mkdir()
    replacement = replace(chosen, output_root=str(other_output),
        output_root_identity=selection._directory_identity(other_output))
    capture = SoftwareInventoryService.capture
    checked = []
    def replace_after_check(service, root, **kwargs):
        result = capture(service, root, **kwargs)
        checked.append(str(root))
        if len(checked) == len(bindings):
            store.save(replacement, revision)
        return result
    monkeypatch.setattr(SoftwareInventoryService, 'capture', replace_after_check)
    with pytest.raises(selection.TrainingSetupSelectionError, match='selection changed during verification'):
        resolver()
    assert checked == [binding.root for binding in bindings]
    current, current_revision = store.snapshot()
    assert current == replacement and current_revision != revision
    assert list(other_output.iterdir()) == []
