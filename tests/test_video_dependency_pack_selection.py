"""Synthetic, read-only selection of an explicit reviewed video runtime."""
from __future__ import annotations

from dataclasses import replace
import hashlib
from pathlib import Path

import pytest

from core.comfy_video_runtime import RuntimeConfig, RuntimeModel, RuntimePreview, SOURCE_FILES
from core.video_dependency_pack import VideoDependencyPackService, VideoPackError
from core.video_dependency_pack_selection import build_runtime_pack_selection


def _sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _state(path: Path) -> list[int]:
    info = path.stat(follow_symlinks=False)
    return [info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns,
            int(getattr(info, "st_file_attributes", 0))]


def _fixture(tmp_path: Path, *, embedded: bool = True) -> RuntimePreview:
    source = tmp_path / "source"
    source.mkdir()
    hashes = {}
    for name in SOURCE_FILES:
        path = source / name
        path.parent.mkdir(parents=True, exist_ok=True)
        raw = ("synthetic " + name).encode()
        path.write_bytes(raw)
        hashes[name] = _sha(raw)
    (source / "requirements.txt").write_bytes(b"av==18.1.0\n")
    (source / "LICENSE").write_bytes(b"synthetic license fixture")
    (source / "comfy" / "extra.py").write_bytes(b"")
    (source / "comfy" / "text_encoders" / "umt5_config_xxl.json").write_bytes(b"{}")
    (source / "app" / "database" / "adapter.py").write_bytes(b"synthetic module")
    for tree in ("comfy_api", "comfy_execution", "comfy_config", "middleware", "alembic_db"):
        package = source / tree
        package.mkdir()
        (package / "__init__.py").write_bytes(b"synthetic package")
    (source / "comfy_api" / "input").mkdir()
    (source / "comfy_api" / "input" / "__init__.py").write_bytes(b"synthetic public API code")
    (source / "comfy_api" / "private").mkdir()
    (source / "comfy_api" / "private" / "secret.py").write_bytes(b"must remain outside pack")
    for name in ("protocol.py", "node_helpers.py", "hook_breaker_ac10a0.py"):
        (source / name).write_bytes(b"synthetic top-level code")
    (source / "alembic.ini").write_bytes(b"synthetic migration config")
    (source / "alembic_db" / "script.py.mako").write_bytes(b"synthetic migration template")
    (source / "alembic_db" / "README.md").write_bytes(b"synthetic migration docs")
    for excluded in ("custom_nodes", "cache", "private", "input", "output", "temp",
                     "Local Only", "local-only"):
        folder = source / "comfy" / excluded
        folder.mkdir()
        (folder / "private.py").write_bytes(b"should never enter a pack")
    (source / "models").mkdir()
    (source / "models" / "private.py").write_bytes(b"should never enter a pack")
    (source / "comfy" / "models").mkdir()
    (source / "comfy" / "models" / "architecture.py").write_bytes(b"synthetic source code")
    runtime = tmp_path / "python"
    runtime.mkdir()
    python = runtime / ("python.exe" if embedded else "Scripts/python.exe")
    python.parent.mkdir(parents=True, exist_ok=True)
    python.write_bytes(b"synthetic executable")
    if embedded:
        (runtime / "python311.dll").write_bytes(b"synthetic DLL")
        (runtime / "python311._pth").write_bytes(b"Lib/site-packages\n")
        package = runtime / "Lib" / "site-packages" / "av"
        package.mkdir(parents=True)
        (package / "__init__.py").write_bytes(b"")
        (package / "decoder.pyd").write_bytes(b"synthetic native module")
        (package / "private-key.pem").write_bytes(b"must remain outside pack")
        ca_bundle = runtime / "Lib" / "site-packages" / "certifi"
        ca_bundle.mkdir()
        (ca_bundle / "cacert.pem").write_bytes(b"synthetic public CA bundle")
        (ca_bundle / "private-key.pem").write_bytes(b"must remain outside pack")
        docs = runtime / "Lib" / "site-packages" / "comfyui_embedded_docs" / "docs"
        docs.mkdir(parents=True)
        (docs / "node.md").write_bytes(b"synthetic public node documentation")
        (docs / "image.webp").write_bytes(b"synthetic public docs image")
        (docs / "private").mkdir()
        (docs / "private" / "secret.md").write_bytes(b"must remain outside pack")
        template_media = runtime / "Lib" / "site-packages" / "comfyui_workflow_templates_media_video"
        template_media.mkdir(parents=True)
        (template_media / "preview.webp").write_bytes(b"synthetic public template asset")
        (template_media / "private").mkdir()
        (template_media / "private" / "secret.webp").write_bytes(b"must remain outside pack")
        transformer = runtime / "Lib" / "site-packages" / "transformers" / "models"
        transformer.mkdir(parents=True)
        (transformer / "wan.py").write_bytes(b"synthetic model code")
        frontend = runtime / "Lib" / "site-packages" / "comfyui_frontend_package" / "static"
        frontend.mkdir(parents=True)
        (frontend / "index.html").write_bytes(b"<html>synthetic</html>")
        (frontend / "app.js").write_bytes(b"synthetic frontend")
        (frontend / "demo.webm").write_bytes(b"synthetic stock frontend asset")
        hidden = runtime / "Lib" / "site-packages" / "cache"
        hidden.mkdir()
        (hidden / "secret.py").write_bytes(b"must remain outside pack")
    models = tmp_path / "selected-models"
    models.mkdir()
    selected = {}
    manifest = {}
    for role in ("transformer", "text_encoder", "vae"):
        path = models / f"{role}.safetensors"
        raw = ("synthetic model " + role).encode()
        path.write_bytes(raw)
        selected[role] = RuntimeModel(role, path, _sha(raw))
        manifest[role] = {"path": str(path), "sha256": _sha(raw), "size": len(raw),
                          "file_name": path.name, "file_state": _state(path)}
    config = RuntimeConfig(source, python, runtime, selected["transformer"],
        selected["text_encoder"], selected["vae"], tmp_path / "workspace", 8188, 1024)
    return RuntimePreview(config, hashes, _sha(python.read_bytes()), manifest,
                          b"{}\n", b"synthetic bootstrap", (str(python),), "a" * 64,
                          10**9, ())


def test_embedded_selection_is_bounded_read_only_and_honest(tmp_path):
    preview = _fixture(tmp_path)
    selection = build_runtime_pack_selection(preview)
    by_role = {item.role: item for item in selection.files}
    assert set(selection.model_roles) == {"transformer", "text_encoder", "vae"}
    assert by_role["interpreter"].sha256 == preview.python_sha256
    assert by_role["dependency_manifest"].relative_path == "source/requirements.txt"
    assert all(by_role[f"model:{role}"].sha256 == preview.model_manifest[role]["sha256"]
               for role in selection.model_roles)
    names = {item.relative_path for item in selection.files}
    assert "source/comfy/extra.py" in names and "runtime/Lib/site-packages/av/__init__.py" in names
    assert "runtime/Lib/site-packages/av/decoder.pyd" in names
    assert "runtime/Lib/site-packages/certifi/cacert.pem" in names
    assert "runtime/Lib/site-packages/certifi/private-key.pem" not in names
    assert "runtime/Lib/site-packages/comfyui_embedded_docs/docs/node.md" in names
    assert "runtime/Lib/site-packages/comfyui_embedded_docs/docs/image.webp" in names
    assert "runtime/Lib/site-packages/comfyui_embedded_docs/docs/private/secret.md" not in names
    assert "runtime/Lib/site-packages/comfyui_workflow_templates_media_video/preview.webp" in names
    assert "runtime/Lib/site-packages/comfyui_workflow_templates_media_video/private/secret.webp" not in names
    assert "runtime/python311.dll" in names and "runtime/python311._pth" in names
    assert "source/comfy/text_encoders/umt5_config_xxl.json" in names
    assert "source/app/database/adapter.py" in names
    assert "source/comfy/models/architecture.py" in names
    for name in ("comfy_api/__init__.py", "comfy_api/input/__init__.py",
                 "comfy_execution/__init__.py", "comfy_config/__init__.py",
                 "middleware/__init__.py", "protocol.py", "node_helpers.py",
                 "hook_breaker_ac10a0.py", "alembic.ini", "alembic_db/__init__.py",
                 "alembic_db/script.py.mako", "alembic_db/README.md"):
        assert "source/" + name in names
    assert "source/comfy_api/private/secret.py" not in names
    assert "runtime/Lib/site-packages/transformers/models/wan.py" in names
    assert "runtime/Lib/site-packages/comfyui_frontend_package/static/index.html" in names
    assert "runtime/Lib/site-packages/comfyui_frontend_package/static/app.js" in names
    assert "runtime/Lib/site-packages/comfyui_frontend_package/static/demo.webm" in names
    assert not any(token in name.casefold() for name in names for token in (
        "private-key", "custom_nodes/", "/cache/", "/output/", "/temp/"))
    assert not any("/input/" in name.casefold() and not name.startswith("source/comfy_api/input/")
                   for name in names)
    assert not (tmp_path / "workspace").exists()
    assert selection.source_revision.startswith("content-sha256:")
    assert not selection.runtime_closure_supplied
    assert "source_vcs_revision_not_supplied" in selection.attribution_gates
    assert "model_license_evidence_not_supplied" in selection.attribution_gates
    assert "native_codec_attribution_not_verified" in selection.attribution_gates
    assert selection.extra_fields["python_runtime_scope"] == "embedded_allowlist_unqualified"
    plan = VideoDependencyPackService().preview(selection, tmp_path / "reviewed-pack",
        disk_free=lambda _parent: 10**12)
    assert plan.manifest_sha256 == selection.fingerprint
    assert not (tmp_path / "reviewed-pack").exists()


def test_unknown_python_layout_keeps_exact_executable_and_reports_gap(tmp_path):
    selection = build_runtime_pack_selection(_fixture(tmp_path, embedded=False))
    names = {item.relative_path for item in selection.files}
    assert "runtime/Scripts/python.exe" in names
    assert "python_runtime_layout_unrecognized" in selection.attribution_gates
    assert selection.extra_fields["python_runtime_scope"] == "executable_only_unknown_layout"
    assert not selection.runtime_closure_supplied


@pytest.mark.parametrize("changed", ["source", "python", "model"])
def test_reviewed_file_change_is_refused(tmp_path, changed):
    preview = _fixture(tmp_path)
    path = {
        "source": Path(preview.config.source_root) / SOURCE_FILES[0],
        "python": Path(preview.config.python_executable),
        "model": Path(preview.config.transformer.path),
    }[changed]
    path.write_bytes(path.read_bytes() + b" changed")
    with pytest.raises(VideoPackError, match="changed"):
        build_runtime_pack_selection(preview)


def test_excluded_subtrees_are_not_descended_into(tmp_path, monkeypatch):
    from core import video_dependency_pack_selection as module
    preview = _fixture(tmp_path)
    original = module.os.scandir
    visited = []

    def tracked(path):
        visited.append(Path(path))
        relative = (Path(path).relative_to(preview.config.source_root) if
                    Path(path).is_relative_to(preview.config.source_root) else
                    Path(path).relative_to(preview.config.python_runtime_root))
        if (any(part.casefold() in (module.GENERATED_DIRS | module.PRIVATE_DIRS)
                for part in relative.parts)
                and relative.as_posix() != "comfy_api/input"):
            pytest.fail(f"excluded directory was traversed: {path}")
        return original(path)

    monkeypatch.setattr(module.os, "scandir", tracked)
    build_runtime_pack_selection(preview)
    assert visited and all(path.is_dir() for path in visited)


def test_cancel_and_visit_bound_stop_selection_without_output(tmp_path, monkeypatch):
    from core import video_dependency_pack_selection as module
    preview = _fixture(tmp_path)
    with pytest.raises(InterruptedError):
        build_runtime_pack_selection(preview, should_cancel=lambda: True)
    monkeypatch.setattr(module, "MAX_VISITED_ENTRIES", 1)
    with pytest.raises(VideoPackError, match="inspection count"):
        build_runtime_pack_selection(preview)
    monkeypatch.setattr(module, "MAX_VISITED_ENTRIES", 80_000)
    monkeypatch.setattr(module, "MAX_FILES", 5)
    with pytest.raises(VideoPackError, match="file-count"):
        build_runtime_pack_selection(preview)
    assert not (tmp_path / "workspace").exists()


def test_supplied_model_license_and_source_evidence_is_preserved(tmp_path):
    preview = _fixture(tmp_path)
    manifest = {role: dict(row) for role, row in preview.model_manifest.items()}
    manifest["transformer"].update(license_id="Apache-2.0",
        license_source={"name": "synthetic fixture", "sha256": "b" * 64},
        source_revision="synthetic-revision")
    preview = replace(preview, model_manifest=manifest)
    selection = build_runtime_pack_selection(preview)
    model = next(item for item in selection.files if item.role == "model:transformer")
    assert model.license_id == "Apache-2.0"
    assert model.source_record["license_source"]["sha256"] == "b" * 64
    assert model.source_record["source_revision"] == "synthetic-revision"


def test_nested_explicit_protected_source_is_not_read(tmp_path, monkeypatch):
    from core import video_dependency_pack_selection as module
    preview = _fixture(tmp_path)
    protected = Path(preview.config.source_root) / "comfy" / "protected_package"
    protected.mkdir()
    (protected / "module.py").write_bytes(b"protected")
    preview = replace(preview, protected_roots=(protected,))
    original = module._hash_file

    def guarded(path, **kwargs):
        if Path(path).is_relative_to(protected):
            pytest.fail("protected source file was read")
        return original(path, **kwargs)

    monkeypatch.setattr(module, "_hash_file", guarded)
    selection = build_runtime_pack_selection(preview)
    assert "explicit_protected_subtree_excluded" in selection.attribution_gates
    assert not any("protected_package" in item.relative_path for item in selection.files)


def test_huge_flat_directory_stops_before_full_materialization(tmp_path, monkeypatch):
    from core import video_dependency_pack_selection as module
    preview = _fixture(tmp_path)
    original = module.os.scandir
    seen = 0

    class CountingScandir:
        def __init__(self, iterator):
            self.iterator = iterator

        def __enter__(self):
            self.iterator.__enter__()
            return self

        def __exit__(self, *args):
            return self.iterator.__exit__(*args)

        def __iter__(self):
            nonlocal seen
            for entry in self.iterator:
                seen += 1
                yield entry

    monkeypatch.setattr(module.os, "scandir", lambda path: CountingScandir(original(path)))
    monkeypatch.setattr(module, "MAX_VISITED_ENTRIES", 1)
    with pytest.raises(VideoPackError, match="inspection count"):
        build_runtime_pack_selection(preview)
    assert seen == 2
