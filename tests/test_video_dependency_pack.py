"""Synthetic selected-file video dependency pack and recovery checks."""
from __future__ import annotations

import hashlib
import json
from dataclasses import replace
from pathlib import Path

import pytest

from core.video_dependency_pack import (
    MANIFEST_NAME, MAX_FILES, MAX_MANIFEST_BYTES, PackFile, PackSelection,
    VideoDependencyPackService, VideoPackError,
)


def _selection(tmp_path: Path, *, closure=True) -> PackSelection:
    source = tmp_path / "selected"
    source.mkdir()
    records = (
        ("model:transformer", "models/wan.safetensors", b"synthetic model bytes"),
        ("source:main", "source/main.py", b"synthetic source bytes"),
        ("interpreter", "runtime/python.exe", b"synthetic interpreter bytes"),
        ("dependency_manifest", "runtime/dependencies.lock", b"av==18.1.0 synthetic pin"),
        ("dependency:av", "runtime/av.whl", b"synthetic dependency bytes"),
    )
    files = []
    for role, relative, raw in records:
        path = source / relative.replace("/", "-")
        path.write_bytes(raw)
        files.append(PackFile(role, path, relative, hashlib.sha256(raw).hexdigest(),
                              len(raw), "synthetic-license-id",
                              {"origin": "synthetic fixture", "license_source": "synthetic"},
                              {"future_file_fact": {"role": role}}))
    return PackSelection(
        tuple(files), ("transformer",), "synthetic-commit-sha", "runtime/python.exe",
        "runtime/dependencies.lock", {"python": "3.11", "comfy_adapter": "wan22-ti2v5b-v1"},
        runtime_closure_supplied=closure,
        attribution_gates=("pending_ffmpeg_codec_attribution",),
        extra_fields={"future_selection": {"keep": [1, 2]}},
    )


def test_installed_embedded_runtime_scale_is_bounded_but_admitted(tmp_path):
    """The old 20,000-file cap refused the reviewed 43,160-file runtime."""
    assert 43_160 < MAX_FILES <= 80_000
    assert 8 * 1024**2 < MAX_MANIFEST_BYTES <= 64 * 1024**2
    selection = _selection(tmp_path)
    source = selection.files[1]
    added = tuple(replace(source, role=f"source:f{index}",
                          relative_path=f"source/module_{index}.py")
                  for index in range(20_000))
    expanded = replace(selection, files=selection.files + added)
    assert len(expanded.files) > 20_000
    assert len(expanded.manifest_dict()["files"]) == len(expanded.files)
    with pytest.raises(VideoPackError, match="bounded"):
        replace(selection, files=selection.files + (source,) * MAX_FILES)


def test_publish_verifies_selected_bytes_and_keeps_sources(tmp_path):
    selection = _selection(tmp_path)
    destination = tmp_path / "offline-pack"
    service = VideoDependencyPackService()
    plan = service.preview(selection, destination)
    assert not destination.exists()
    assert plan.destination_confirmation_required
    with pytest.raises(VideoPackError, match="destination confirmation"):
        service.publish(plan)
    assert not destination.exists() and not service._journal_path(destination).exists()
    result = service.publish(plan, destination_confirmed=True)
    assert result.status == "published"
    verified = service.verify(destination, expected_fingerprint=plan.manifest_sha256)
    assert verified.selected_files_verified and verified.declared_runtime_closure_supplied
    assert not verified.independently_offline_qualified
    assert "pending_ffmpeg_codec_attribution" in verified.unresolved_gates
    assert "distribution_license_review_not_qualified" in verified.unresolved_gates
    assert "runtime_dependency_closure_not_independently_verified" in verified.unresolved_gates
    assert "independent_offline_execution_not_qualified" in verified.unresolved_gates
    assert verified.manifest["future_selection"] == {"keep": [1, 2]}
    assert verified.manifest["files"][0]["future_file_fact"] == {"role": "model:transformer"}
    assert all(item.path.read_bytes() for item in selection.files)
    assert not service._journal_path(destination).exists()
    with pytest.raises(FileExistsError):
        service.preview(selection, destination)
    with pytest.raises(VideoPackError, match="differs"):
        service.verify(destination, expected_fingerprint="0" * 64)


def test_pack_preserves_empty_python_package_markers(tmp_path):
    selection = _selection(tmp_path)
    marker = tmp_path / "__init__.py"
    marker.write_bytes(b"")
    empty_file = PackFile("source:package_marker", marker, "source/package/__init__.py",
        hashlib.sha256(b"").hexdigest(), 0, "synthetic-license-id",
        {"origin": "synthetic fixture"})
    selection = replace(selection, files=selection.files + (empty_file,))
    destination = tmp_path / "offline-pack"
    service = VideoDependencyPackService()
    result = service.publish(service.preview(selection, destination), destination_confirmed=True)
    assert result.status == "published"
    assert (destination / empty_file.relative_path).read_bytes() == b""
    assert service.verify(destination).selected_files_verified
    (destination / empty_file.relative_path).write_bytes(b"changed")
    with pytest.raises(VideoPackError):
        service.verify(destination)


def test_unknown_version_unlisted_or_corrupt_payload_fails_closed(tmp_path):
    selection = _selection(tmp_path)
    destination = tmp_path / "offline-pack"
    service = VideoDependencyPackService()
    assert service.publish(service.preview(selection, destination), destination_confirmed=True).status == "published"
    manifest = destination / MANIFEST_NAME
    payload = json.loads(manifest.read_text(encoding="utf-8"))
    payload["schema_version"] = 2
    manifest.write_text(json.dumps(payload), encoding="utf-8")
    with pytest.raises(VideoPackError, match="Unknown or noncanonical"):
        service.verify(destination)
    manifest.write_bytes(b"{}\n")
    with pytest.raises(VideoPackError):
        service.verify(destination)


def test_stale_source_low_space_and_cancel_before_publish_leave_no_pack(tmp_path):
    selection = _selection(tmp_path)
    service = VideoDependencyPackService()
    destination = tmp_path / "offline-pack"
    with pytest.raises(VideoPackError, match="staging space"):
        service.preview(selection, destination, disk_free=lambda _parent: 1)
    with pytest.raises(InterruptedError):
        service.preview(selection, destination, should_cancel=lambda: True)
    plan = service.preview(selection, destination)
    selection.files[0].path.write_bytes(b"mutated")
    with pytest.raises(VideoPackError, match="changed"):
        service.publish(plan, destination_confirmed=True)
    assert not destination.exists() and not service._journal_path(destination).exists()


def test_cancel_during_stage_requires_recovery_then_discards_only_owned_stage(tmp_path):
    selection = _selection(tmp_path)
    destination = tmp_path / "offline-pack"
    service = VideoDependencyPackService()
    plan = service.preview(selection, destination)
    checks = 0

    def cancel_after_journal():
        nonlocal checks
        checks += 1
        return checks >= 3

    result = service.publish(plan, destination_confirmed=True, should_cancel=cancel_after_journal)
    assert result.status == "recovery_required"
    assert not destination.exists() and service._journal_path(destination).is_file()
    with pytest.raises(VideoPackError, match="destination confirmation"):
        service.recover(destination, selection=selection, action="discard")
    held = service.recover(destination, selection=selection, action="finish", destination_confirmed=True)
    assert held.status == "recovery_required"
    discarded = service.recover(destination, selection=selection, action="discard", destination_confirmed=True)
    assert discarded.status == "discarded"
    assert not service._journal_path(destination).exists()
    assert not destination.exists() and all(item.path.is_file() for item in selection.files)


def test_complete_stage_can_publish_after_interruption_and_restart(tmp_path, monkeypatch):
    selection = _selection(tmp_path)
    destination = tmp_path / "offline-pack"
    service = VideoDependencyPackService()
    plan = service.preview(selection, destination)
    original = service._publish_stage
    monkeypatch.setattr(service, "_publish_stage", lambda *_args: (_ for _ in ()).throw(OSError("interrupted before rename")))
    interrupted = service.publish(plan, destination_confirmed=True)
    assert interrupted.status == "recovery_required" and not destination.exists()
    monkeypatch.setattr(service, "_publish_stage", original)
    restarted = VideoDependencyPackService()
    result = restarted.recover(destination, selection=selection, destination_confirmed=True)
    assert result.status == "published"
    assert restarted.verify(destination, expected_fingerprint=plan.manifest_sha256).file_count == 5
    assert not restarted._journal_path(destination).exists()


def test_recovery_refuses_unknown_stage_content_without_deletion(tmp_path):
    selection = _selection(tmp_path)
    destination = tmp_path / "offline-pack"
    service = VideoDependencyPackService()
    plan = service.preview(selection, destination)
    calls = 0

    def cancel():
        nonlocal calls
        calls += 1
        return calls >= 3

    assert service.publish(plan, destination_confirmed=True, should_cancel=cancel).status == "recovery_required"
    journal = service._journal_path(destination)
    stage = destination.parent / json.loads(journal.read_text(encoding="utf-8"))["stage"]
    unknown = stage / "not-owned.txt"
    unknown.write_bytes(b"foreign")
    with pytest.raises(VideoPackError, match="unowned"):
        service.recover(destination, selection=selection, action="discard", destination_confirmed=True)
    assert unknown.read_bytes() == b"foreign" and journal.exists()


def test_reparse_source_and_invalid_roles_hold_before_read(tmp_path, monkeypatch):
    selection = _selection(tmp_path)
    destination = tmp_path / "offline-pack"
    service = VideoDependencyPackService()
    from core import video_dependency_pack as module
    original = module._redirected
    monkeypatch.setattr(module, "_redirected", lambda path: path == selection.files[0].path or original(path))
    with pytest.raises(VideoPackError, match="redirected"):
        service.preview(selection, destination)
    monkeypatch.setattr(module, "_redirected", original)
    with pytest.raises(VideoPackError):
        PackFile("model:transformer", selection.files[0].path, "../escape", "a" * 64,
                 1, "synthetic", {"origin": "synthetic"})
    for unsafe in ("CON", "dir/NUL.txt", "dir/name.", "dir/name ", "dir/a?.bin"):
        with pytest.raises(VideoPackError, match="unsafe"):
            PackFile("model:transformer", selection.files[0].path, unsafe, "a" * 64,
                     1, "synthetic", {"origin": "synthetic"})
    with pytest.raises(VideoPackError, match="unsafe"):
        service.preview(selection, tmp_path / "NUL")
    from dataclasses import replace
    with pytest.raises(VideoPackError, match="parent directory"):
        PackSelection((replace(selection.files[0], relative_path="runtime"), *selection.files[1:]),
                      selection.model_roles, selection.source_revision,
                      selection.interpreter_relative_path,
                      selection.dependency_manifest_relative_path,
                      selection.compatibility_pins)
    with pytest.raises(VideoPackError):
        PackSelection(selection.files, ("other",), selection.source_revision,
                      selection.interpreter_relative_path,
                      selection.dependency_manifest_relative_path,
                      selection.compatibility_pins)


def test_missing_runtime_closure_remains_explicit_gate(tmp_path):
    selection = _selection(tmp_path, closure=False)
    destination = tmp_path / "offline-pack"
    service = VideoDependencyPackService()
    assert service.publish(service.preview(selection, destination), destination_confirmed=True).status == "published"
    verified = service.verify(destination)
    assert not verified.declared_runtime_closure_supplied
    assert "runtime_dependency_closure_not_supplied" in verified.unresolved_gates


def test_destination_appearing_after_preview_is_never_overwritten(tmp_path):
    selection = _selection(tmp_path)
    destination = tmp_path / "offline-pack"
    service = VideoDependencyPackService()
    plan = service.preview(selection, destination)
    destination.mkdir()
    sentinel = destination / "existing.txt"
    sentinel.write_bytes(b"keep")
    with pytest.raises(FileExistsError):
        service.publish(plan, destination_confirmed=True)
    assert sentinel.read_bytes() == b"keep"
    assert not service._journal_path(destination).exists()


def test_recovery_rejects_corrupt_stage_and_changed_selection(tmp_path, monkeypatch):
    selection = _selection(tmp_path)
    destination = tmp_path / "offline-pack"
    service = VideoDependencyPackService()
    plan = service.preview(selection, destination)
    monkeypatch.setattr(service, "_publish_stage", lambda *_args: (_ for _ in ()).throw(OSError("interrupt")))
    assert service.publish(plan, destination_confirmed=True).status == "recovery_required"
    journal = service._journal_path(destination)
    stage = destination.parent / json.loads(journal.read_text(encoding="utf-8"))["stage"]
    with pytest.raises(VideoPackError, match="exact selected"):
        from dataclasses import replace
        service.recover(destination, selection=replace(selection, source_revision="different"),
                        destination_confirmed=True)
    selected = stage / selection.files[0].relative_path
    selected.write_bytes(b"corrupt")
    result = VideoDependencyPackService().recover(destination, selection=selection,
                                                  destination_confirmed=True)
    assert result.status == "recovery_required"
    assert not destination.exists() and journal.exists()
