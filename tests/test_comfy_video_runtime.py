"""Owned-runtime preflight using tiny synthetic safetensors and fake processes."""
from dataclasses import replace
from hashlib import sha256
import json
from pathlib import Path
import builtins
import os
import runpy
import sys
import threading

import pytest
import core.comfy_video_runtime as runtime_module

from core.comfy_video_runtime import (
    SOURCE_FILES, RuntimeBoundaryError, RuntimeConfig, RuntimeModel, RuntimeStartRecoveryError,
    get_held_runtime_recovery, preview_runtime, runtime_process_environment,
    start_runtime, stop_runtime, verify_runtime,
)


def _tensor(path: Path, value: int) -> str:
    header = json.dumps({"weight": {"dtype": "U8", "shape": [1],
                                    "data_offsets": [0, 1]}}).encode()
    content = len(header).to_bytes(8, "little") + header + bytes([value])
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)
    return sha256(content).hexdigest()


def _fixture(tmp_path):
    source = tmp_path / "source"
    for rel in SOURCE_FILES:
        file = source / rel
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text("synthetic " + rel, encoding="utf-8")
    runtime = tmp_path / "python-runtime"
    runtime.mkdir()
    python = runtime / "python.exe"
    python.write_bytes(b"synthetic interpreter")
    models = tmp_path / "model-roots"
    transformer = models / "transformer" / "wan5b.safetensors"
    encoder = models / "encoder" / "umt5.safetensors"
    vae = models / "vae" / "wanvae.safetensors"
    a, b, c = (_tensor(path, index) for index, path in enumerate(
        (transformer, encoder, vae), start=1))
    config = RuntimeConfig(source, python, runtime,
        RuntimeModel("transformer", transformer, a),
        RuntimeModel("text_encoder", encoder, b),
        RuntimeModel("vae", vae, c), tmp_path / "owned-run-1", 8189, 1024)
    return config


def _preview(config, **kwargs):
    return preview_runtime(config, disk_free=lambda path: 1_000_000, **kwargs)


class FakeProcess:
    pid = 49201

    def __init__(self):
        self.alive = True
        self.terminated = False

    def poll(self):
        return None if self.alive else 0

    def terminate(self):
        self.terminated = True
        self.alive = False

    def wait(self, timeout):
        return 0

    def kill(self):
        self.alive = False


@pytest.fixture(autouse=True)
def _isolate_fake_runtime_claim():
    # This module launches only fake processes; prevent one test's held fake from
    # changing another test's process-wide ownership assertion.
    with runtime_module._runtime_lock:
        runtime_module._active_process = None
        runtime_module._recovery_receipt = None
    yield
    with runtime_module._runtime_lock:
        runtime_module._active_process = None
        runtime_module._recovery_receipt = None


def _launch(preview, calls):
    process = FakeProcess()

    def popen(argv, **kwargs):
        calls.append((argv, kwargs))
        return process

    receipt = start_runtime(preview, confirmed=True, popen=popen,
                            disk_free=lambda path: 1_000_000)
    return receipt, process


def test_preview_is_read_only_and_binds_only_selected_exact_files(tmp_path):
    config = _fixture(tmp_path)
    plan = _preview(config)
    assert not Path(config.workspace_root).exists()
    assert plan.model_bindings["transformer"] == {
        "resource_id": "sha256:" + config.transformer.sha256,
        "file_name": "wan5b.safetensors"}
    extra = json.loads(plan.config_bytes)
    assert extra["collectigen_transformer"] == {
        "is_default": True, "diffusion_models": str(Path(config.transformer.path).parent)}
    assert extra["collectigen_text_encoder"]["text_encoders"] == str(Path(config.text_encoder.path).parent)
    assert extra["collectigen_vae"]["vae"] == str(Path(config.vae.path).parent)
    assert set(plan.source_hashes) == set(SOURCE_FILES)
    assert plan.command[0] == str(config.python_executable)
    assert plan.command[1] == str(Path(config.workspace_root) / "bootstrap.py")
    assert plan.command[2] == str(Path(config.source_root) / "main.py")
    assert plan.command[-4:] == ("--listen", "127.0.0.1", "--port", "8189")
    assert "--disable-all-custom-nodes" in plan.command
    assert "--disable-auto-launch" in plan.command
    for role in ('user', 'input', 'output', 'temp'):
        assert plan.command[plan.command.index('--' + role + '-directory') + 1] == str(Path(config.workspace_root) / role)
    assert plan.command[plan.command.index('--database-url') + 1] == 'sqlite:///' + (Path(config.workspace_root) / 'user' / 'comfyui.db').as_posix()


def test_preview_refuses_wrong_model_duplicate_basename_and_source_config(tmp_path):
    config = _fixture(tmp_path)
    with pytest.raises(RuntimeBoundaryError, match="hash differs"):
        _preview(replace(config, transformer=replace(config.transformer, sha256="d" * 64)))
    same_name = Path(config.vae.path).with_name("wan5b.safetensors")
    duplicate_sha = _tensor(same_name, 3)
    with pytest.raises(RuntimeBoundaryError, match="Duplicate selected model basenames"):
        _preview(replace(config, vae=replace(config.vae,
            path=same_name, sha256=duplicate_sha)))
    (Path(config.source_root) / "extra_model_paths.yaml").write_text("foreign: {}")
    with pytest.raises(RuntimeBoundaryError, match="unreviewed model directories"):
        _preview(config)


def test_preview_refuses_redirect_and_protected_workspace(tmp_path):
    config = _fixture(tmp_path)
    link = tmp_path / "model-link.safetensors"
    try:
        link.symlink_to(config.transformer.path)
    except (OSError, NotImplementedError):
        pytest.skip("Symlinks unavailable")
    with pytest.raises((RuntimeError, RuntimeBoundaryError), match="redirected"):
        _preview(replace(config, transformer=replace(config.transformer, path=link)))
    with pytest.raises(RuntimeBoundaryError, match="protected root"):
        _preview(config, protected_roots=(tmp_path / "owned-run-1",))
    with pytest.raises(RuntimeBoundaryError, match="inside the explicit runtime root"):
        _preview(replace(config, python_runtime_root=tmp_path / "source"))


def test_start_receipt_revalidation_and_owned_stop(tmp_path):
    config = _fixture(tmp_path)
    plan = _preview(config)
    calls = []
    with pytest.raises(RuntimeBoundaryError, match="confirmation"):
        start_runtime(plan, popen=lambda *a, **k: None)
    assert not Path(config.workspace_root).exists()
    receipt, process = _launch(plan, calls)
    assert calls[0][0] == plan.command
    assert calls[0][1]["cwd"] == str(config.source_root)
    env = calls[0][1]['env']
    for key in ('HF_HOME','TORCH_HOME','TRITON_CACHE_DIR','CUDA_CACHE_PATH','TMP','TEMP','TORCHINDUCTOR_CACHE_DIR'):
        assert Path(env[key]).is_relative_to(Path(config.workspace_root))
        assert Path(env[key]).is_dir()
    assert env['PYTHONDONTWRITEBYTECODE'] == '1'
    assert env['PYTHONNOUSERSITE'] == '1'
    assert Path(env['USERPROFILE']).is_relative_to(Path(config.workspace_root))
    assert Path(env['APPDATA']).is_relative_to(Path(config.workspace_root))
    assert Path(env['LOCALAPPDATA']).is_relative_to(Path(config.workspace_root))
    assert Path(env['TMPDIR']).is_relative_to(Path(config.workspace_root))
    assert Path(env['HF_HUB_CACHE']).is_relative_to(Path(config.workspace_root))
    assert (Path(config.workspace_root) / 'bootstrap.py').read_bytes() == plan.bootstrap_bytes
    assert receipt.receipt_path.exists()
    assert verify_runtime(receipt, disk_free=lambda path: 1_000_000).fingerprint == plan.fingerprint
    with pytest.raises(RuntimeBoundaryError, match="confirmation"):
        stop_runtime(receipt)
    assert process.alive
    stop_runtime(receipt, confirmed=True)
    assert process.terminated
    with pytest.raises(RuntimeBoundaryError, match="not running"):
        verify_runtime(receipt, disk_free=lambda path: 1_000_000)


def test_second_video_draft_waits_for_first_owned_runtime_to_exit(tmp_path):
    first = _preview(_fixture(tmp_path))
    second = _preview(replace(first.config, workspace_root=tmp_path / "owned-run-2", port=8190))
    receipt, process = _launch(first, [])
    calls = []
    with pytest.raises(RuntimeBoundaryError, match="Stop the previous Video draft runtime first"):
        _launch(second, calls)
    assert not calls and not Path(second.config.workspace_root).exists()
    stop_runtime(receipt, confirmed=True)
    assert not process.alive
    next_receipt, _ = _launch(second, calls)
    assert calls and next_receipt.preview == second


def test_concurrent_starts_reserve_one_slot_before_popen(tmp_path):
    first = _preview(_fixture(tmp_path))
    second = _preview(replace(first.config, workspace_root=tmp_path / "owned-run-2", port=8190))
    entered, release = threading.Event(), threading.Event()
    results = []
    process = FakeProcess()

    def popen(*_args, **_kwargs):
        entered.set()
        assert release.wait(5)
        return process

    def first_start():
        try:
            results.append(start_runtime(first, confirmed=True, popen=popen,
                disk_free=lambda path: 1_000_000))
        except BaseException as exc:
            results.append(exc)

    worker = threading.Thread(target=first_start)
    worker.start()
    try:
        assert entered.wait(5)
        calls = []
        with pytest.raises(RuntimeBoundaryError, match="Stop the previous Video draft runtime first"):
            _launch(second, calls)
        assert not calls and not Path(second.config.workspace_root).exists()
    finally:
        release.set()
        worker.join(5)
    assert not worker.is_alive() and len(results) == 1
    assert not isinstance(results[0], BaseException)
    stop_runtime(results[0], confirmed=True)


def test_failed_start_releases_slot_but_failed_stop_retains_it(tmp_path):
    first = _preview(_fixture(tmp_path))
    second = _preview(replace(first.config, workspace_root=tmp_path / "owned-run-2", port=8190))
    def failed_popen(*_args, **_kwargs):
        raise OSError("synthetic launch failure")
    with pytest.raises(OSError, match="synthetic launch failure"):
        start_runtime(first, confirmed=True, popen=failed_popen,
                      disk_free=lambda path: 1_000_000)
    receipt, process = _launch(second, [])
    real_terminate, real_wait = process.terminate, process.wait
    process.terminate = lambda: None
    def failed_wait(timeout):
        raise RuntimeError("synthetic stop failure")
    process.wait = failed_wait
    with pytest.raises(RuntimeError, match="synthetic stop failure"):
        stop_runtime(receipt, confirmed=True)
    third = _preview(replace(first.config, workspace_root=tmp_path / "owned-run-3", port=8191))
    with pytest.raises(RuntimeBoundaryError, match="Stop the previous Video draft runtime first"):
        _launch(third, [])
    process.terminate, process.wait = real_terminate, real_wait
    stop_runtime(receipt, confirmed=True)
    next_receipt, _ = _launch(third, [])
    assert next_receipt.preview == third


def test_postspawn_receipt_failure_retains_exact_recoverable_handle(tmp_path, monkeypatch):
    first = _preview(_fixture(tmp_path))
    other = _preview(replace(first.config, workspace_root=tmp_path / "owned-run-2", port=8190))
    process = FakeProcess()
    real_terminate, real_wait = process.terminate, process.wait
    process.terminate = lambda: None
    def failed_wait(timeout):
        raise RuntimeError("synthetic cleanup failure")
    process.wait = failed_wait
    original_unlink = Path.unlink
    def failed_pending_unlink(path, *args, **kwargs):
        if path == Path(first.config.workspace_root) / "runtime.pending.json":
            raise OSError("synthetic pending removal failure")
        return original_unlink(path, *args, **kwargs)
    with monkeypatch.context() as patch:
        patch.setattr(Path, "unlink", failed_pending_unlink)
        with pytest.raises(RuntimeStartRecoveryError, match="may still be running") as caught:
            start_runtime(first, confirmed=True, popen=lambda *a, **k: process,
                          disk_free=lambda path: 1_000_000)
    held = get_held_runtime_recovery(first)
    with pytest.raises(RuntimeBoundaryError, match="failed startup"):
        verify_runtime(held)
    assert held is caught.value.receipt
    assert held.process is process and held.pid == process.pid
    assert get_held_runtime_recovery(other) is None
    with pytest.raises(RuntimeBoundaryError, match="Stop the previous Video draft runtime first"):
        _launch(other, [])
    process.terminate, process.wait = real_terminate, real_wait
    stop_runtime(held, confirmed=True)
    assert get_held_runtime_recovery(first) is None
    receipt, _ = _launch(other, [])
    assert receipt.preview == other


def test_changed_source_or_model_blocks_start_and_execution(tmp_path):
    config = _fixture(tmp_path)
    preview = _preview(config)
    (Path(config.source_root) / "server.py").write_text("changed", encoding="utf-8")
    with pytest.raises(RuntimeBoundaryError, match="changed since preview"):
        _launch(preview, [])
    preview = _preview(config)
    receipt, _ = _launch(preview, [])
    _tensor(Path(config.vae.path), 9)
    with pytest.raises(RuntimeBoundaryError, match="hash differs"):
        verify_runtime(receipt, disk_free=lambda path: 1_000_000)


def test_source_config_appearing_after_preview_blocks_before_process_start(tmp_path):
    config = _fixture(tmp_path)
    preview = _preview(config)
    (Path(config.source_root) / 'extra_model_paths.yaml').write_text('unreviewed: {}')
    calls = []
    with pytest.raises(RuntimeBoundaryError, match='unreviewed model directories'):
        _launch(preview, calls)
    assert not calls and not Path(config.workspace_root).exists()


def test_receipt_or_config_tamper_blocks_bound_submission(tmp_path):
    config = _fixture(tmp_path)
    receipt, _ = _launch(_preview(config), [])
    config_path = Path(config.workspace_root) / "extra_model_paths.yaml"
    config_path.write_text("{}")
    with pytest.raises(RuntimeBoundaryError, match="config changed"):
        verify_runtime(receipt, disk_free=lambda path: 1_000_000)
    config_path.write_bytes(receipt.preview.config_bytes)
    receipt.receipt_path.write_text("{}")
    with pytest.raises(RuntimeBoundaryError, match="receipt differs"):
        verify_runtime(receipt, disk_free=lambda path: 1_000_000)


def test_inherited_user_cache_paths_are_scrubbed_without_losing_os_gpu_essentials(tmp_path):
    env = runtime_process_environment(tmp_path / 'owned', {
        'Path': 'system-path', 'SystemRoot': 'C:/Windows', 'CUDA_VISIBLE_DEVICES': '1',
        'USERPROFILE': 'C:/other-user', 'APPDATA': 'C:/other-user/Roaming',
        'LOCALAPPDATA': 'C:/other-user/Local', 'TMPDIR': 'C:/other-user/tmp',
        'HF_HUB_CACHE': 'C:/other-user/hf', 'HF_TOKEN': 'secret',
        'HF_HUB_OFFLINE': '1',
        'PYTHONPATH': 'C:/other-user/python', 'PIP_INDEX_URL': 'https://example.invalid',
        'XDG_RUNTIME_DIR': 'C:/other-user/runtime', 'COMFYUI_EXTRA_PATHS': 'C:/other-user/models',
    })
    assert env['Path'] == 'system-path' and env['SystemRoot'] == 'C:/Windows'
    assert env['CUDA_VISIBLE_DEVICES'] == '1'
    assert env['HF_HUB_OFFLINE'] == '1'
    for key in ('USERPROFILE', 'APPDATA', 'LOCALAPPDATA', 'TMPDIR', 'HF_HUB_CACHE'):
        assert Path(env[key]).is_relative_to(tmp_path / 'owned')
    for key in ('HF_TOKEN', 'PYTHONPATH', 'PIP_INDEX_URL', 'XDG_RUNTIME_DIR', 'COMFYUI_EXTRA_PATHS'):
        assert key not in env


def test_bootstrap_refuses_late_source_extra_config_before_read(tmp_path, monkeypatch):
    config = _fixture(tmp_path)
    receipt, _ = _launch(_preview(config), [])
    source_extra = Path(config.source_root) / 'extra_model_paths.yaml'
    read_calls = []
    original_open = builtins.open
    def fake_main(path, *, run_name):
        assert path == str(Path(config.source_root) / 'main.py') and run_name == '__main__'
        source_extra.write_text('foreign: private-path', encoding='utf-8')
        with pytest.raises(RuntimeError, match='Unreviewed source-root'):
            os.path.isfile(source_extra)
        with pytest.raises(RuntimeError, match='Unreviewed source-root'):
            builtins.open(source_extra).read()
        read_calls.append('blocked')
    monkeypatch.setattr(runpy, 'run_path', fake_main)
    monkeypatch.setattr(sys, 'argv', [str(Path(config.workspace_root) / 'bootstrap.py'),
                                    str(Path(config.source_root) / 'main.py')])
    exec(receipt.preview.bootstrap_bytes, {'__name__': '__main__'})
    assert read_calls == ['blocked'] and builtins.open is original_open


def test_bootstrap_only_reads_exact_reviewed_owned_config(tmp_path, monkeypatch):
    config = _fixture(tmp_path)
    receipt, _ = _launch(_preview(config), [])
    config_path = Path(config.workspace_root) / 'extra_model_paths.yaml'
    def fake_main(path, *, run_name):
        assert builtins.open(config_path).read() == receipt.preview.config_bytes.decode()
        config_path.write_text('{}', encoding='utf-8')
        with pytest.raises(RuntimeError, match='Owned model path config changed'):
            builtins.open(config_path).read()
    monkeypatch.setattr(runpy, 'run_path', fake_main)
    monkeypatch.setattr(sys, 'argv', [str(Path(config.workspace_root) / 'bootstrap.py'),
                                    str(Path(config.source_root) / 'main.py')])
    exec(receipt.preview.bootstrap_bytes, {'__name__': '__main__'})
    with pytest.raises(RuntimeBoundaryError, match='model-path config changed'):
        verify_runtime(receipt, disk_free=lambda path: 1_000_000)


def test_bootstrap_tamper_blocks_bound_submission(tmp_path):
    config = _fixture(tmp_path)
    receipt, _ = _launch(_preview(config), [])
    (Path(config.workspace_root) / 'bootstrap.py').write_text('changed', encoding='utf-8')
    with pytest.raises(RuntimeBoundaryError, match='bootstrap changed'):
        verify_runtime(receipt, disk_free=lambda path: 1_000_000)


def test_protected_loader_requires_pinned_source_not_a_mode_boolean(tmp_path):
    config = replace(_fixture(tmp_path), protected_loader=True)
    with pytest.raises((OSError, RuntimeBoundaryError)):
        _preview(config)


def test_protected_bootstrap_binds_only_exact_files_and_owned_identity_route(tmp_path, monkeypatch):
    import asyncio
    import types
    config = replace(_fixture(tmp_path), protected_loader=True)
    hashes = {rel: sha256((Path(config.source_root) / rel).read_bytes()).hexdigest() for rel in SOURCE_FILES}
    monkeypatch.setattr(runtime_module, 'LOADER_SOURCE_HASHES', hashes)
    preview = _preview(config)
    workspace = Path(config.workspace_root); workspace.mkdir()
    (workspace / 'extra_model_paths.yaml').write_bytes(preview.config_bytes)
    folder = types.ModuleType('folder_paths')
    folder.get_full_path_or_raise = lambda *args: 'unreviewed'
    server = types.ModuleType('server')
    calls = {}
    class Routes:
        def get(self, route):
            return lambda callback: calls.update(route=route, callback=callback)
    class Server:
        def __init__(self): self.routes = Routes()
        def add_routes(self): calls['original'] = True
    server.PromptServer = Server
    server.web = types.SimpleNamespace(json_response=lambda value: value)
    monkeypatch.setitem(sys.modules, 'folder_paths', folder)
    monkeypatch.setitem(sys.modules, 'server', server)
    monkeypatch.setenv('COLLECTIGEN_RUNTIME_NONCE', 'a' * 32)
    monkeypatch.setattr(sys, 'argv', [str(workspace / 'bootstrap.py'), str(Path(config.source_root) / 'main.py')])
    original_import = builtins.__import__
    def fake_main(*args, **kwargs):
        __import__('folder_paths')
        assert folder.get_full_path_or_raise('unet', config.transformer.path.name) == str(config.transformer.path)
        assert folder.get_filename_list('text_encoders') == [config.text_encoder.path.name]
        assert folder.get_folder_paths('embeddings') == []
        with pytest.raises(RuntimeError, match='three model files'):
            folder.get_full_path_or_raise('vae', 'foreign.safetensors')
        Server().add_routes()
    monkeypatch.setattr(runpy, 'run_path', fake_main)
    exec(preview.bootstrap_bytes, {'__name__': '__main__'})
    assert builtins.__import__ is original_import and calls['original']
    assert calls['route'] == '/collectigen/runtime/' + 'a' * 32
    identity = asyncio.run(calls['callback'](None))
    assert identity['binding_digest'] == runtime_module.protected_binding(preview)['binding_digest']
    assert identity['pid'] == os.getpid()
