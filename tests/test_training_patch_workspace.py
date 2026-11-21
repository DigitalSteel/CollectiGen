"""The trainer's namespace import stays within its owned patch workspace."""
import hashlib
import importlib
import os
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest

from core import training_process as process
from core import training_source_loader as loader
from tools import training_execution_worker as worker
from tools import training_runtime_probe as probe


def fixture(tmp_path):
    raw = (b'import importlib, os, sys\n'
           b'sys.path.append(os.path.dirname(__file__))\n'
           b'importlib.import_module("generated_lora.weights")\n')
    original = tmp_path / 'application-preparation' / 'train_network.py'
    original.parent.mkdir(); original.write_bytes(raw)
    work = tmp_path / 'run' / 'work'; work.mkdir(parents=True)
    selected = process.ProcessInput.capture(original)
    context = SimpleNamespace(work=work, patch=original,
        inputs={'prepared_patch': {'sha256': selected.sha256, 'state': list(selected.state)}})
    return context, raw


@pytest.mark.parametrize('local', [False, True])
def test_namespace_import_reproduces_old_denial_and_accepts_owned_copy(tmp_path, monkeypatch, local):
    context, raw = fixture(tmp_path)
    source = tmp_path / 'trainer'; namespace = source / 'generated_lora'; namespace.mkdir(parents=True)
    (namespace / 'weights.py').write_text('generated = True\n', encoding='utf-8')
    path = worker.stage_execution_patch(context, process, raw) if local else context.patch
    assert path.read_bytes() == context.patch.read_bytes() == raw
    callbacks = []
    monkeypatch.setattr(sys, 'addaudithook', callbacks.append)
    guard = probe.install_guard(context.work.parent, (source,), read_files=(context.patch,),
        profile='local-processing-v1')
    original_listdir = os.listdir
    def checked_listdir(path):
        callbacks[0]('os.listdir', (path,))
        return original_listdir(path)
    monkeypatch.setattr(importlib._bootstrap_external._os, 'listdir', checked_listdir)
    monkeypatch.setattr(sys, 'path', [str(source)])
    monkeypatch.setattr(sys, 'path_importer_cache', {})
    monkeypatch.setattr(sys, 'dont_write_bytecode', True)
    for name in ('train_network', 'generated_lora', 'generated_lora.weights'):
        monkeypatch.delitem(sys.modules, name, raising=False)
    try:
        loader.load_source_module('train_network', loader.SourceFile(path, hashlib.sha256(raw).hexdigest(), len(raw)), expected_path=path)
        assert sys.modules['generated_lora.weights'].generated
        assert set(guard) == (set() if local else {'external_directory_denied'})
        with pytest.raises(probe.ProbeDenied):
            callbacks[0]('os.listdir', (context.patch.parent,))
    finally:
        for name in ('train_network', 'generated_lora', 'generated_lora.weights'):
            sys.modules.pop(name, None)


@pytest.mark.parametrize('fault', ['bytes', 'size', 'occupied'])
def test_patch_copy_rejects_drift_and_never_overwrites(tmp_path, fault):
    context, raw = fixture(tmp_path)
    retained = context.work / 'prepared-source'
    if fault == 'bytes': raw += b'# changed\n'
    elif fault == 'size': context.inputs['prepared_patch']['state'][2] += 1
    else:
        retained.mkdir(); (retained / 'train_network.py').write_bytes(b'keep generated old patch')
    with pytest.raises((worker.WorkerError, FileExistsError)):
        worker.stage_execution_patch(context, process, raw)
    if fault == 'occupied': assert (retained / 'train_network.py').read_bytes() == b'keep generated old patch'
    else: assert not retained.exists()
