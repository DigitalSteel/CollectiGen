"""Synthetic retained scan choices; no saved record grants file authority."""
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

import core.model_scan_review as module
from core.model_resource_registry import ModelResourceError, ModelResourceRegistry
from core.model_workspace import IndexDeclaration, ModelWorkspace
from core.model_scan_review import ModelScanReviewService


def model_bytes(value=b"1234"):
    header = json.dumps({"__metadata__": {"unknown": "private model header not retained"},
        "w": {"dtype": "F32", "shape": [1], "data_offsets": [0, 4]}}).encode()
    return len(header).to_bytes(8, "little") + header + value


@pytest.fixture
def review(tmp_path):
    root = tmp_path / "models"; root.mkdir()
    for index in range(2):
        (root / f"model-{index}.safetensors").write_bytes(model_bytes(bytes([index]) * 4))
    workspace = ModelWorkspace(ModelResourceRegistry(tmp_path / "registry" / "models.json"))
    service = ModelScanReviewService(workspace)
    preview = workspace.preview_folder(root)
    declarations = tuple(IndexDeclaration(row.path, "lora", "Custom family") for row in preview.inspections)
    draft = service.capture(preview, declarations=declarations, selected_paths=[declarations[0].path])
    return service, preview, draft, tmp_path / "review.json"


def test_capture_and_reopen_preserve_choices_without_inspecting_saved_paths(review, monkeypatch):
    service, _, draft, path = review
    draft = replace(draft, held=(("unsupported.bin", "Unsupported format"),))
    digest = service.save(path, draft)
    raw = path.read_text(encoding="utf-8")
    assert "container" not in raw and "private model header" not in raw and "file_state" not in raw
    original = module._path
    def guard(value, roots=()):
        assert Path(value) == path
        return original(value, roots)
    monkeypatch.setattr(module, "_path", guard)
    monkeypatch.setattr(module, "inspect_model_resource", lambda *a, **k: pytest.fail("No model reads on reopen"))
    monkeypatch.setattr(service.workspace.registry, "snapshot", lambda: pytest.fail("No registry read on reopen"))
    reopened, token = service.read(path)
    assert reopened == draft and token == digest


def test_fresh_revalidation_returns_real_inspections_and_requires_explicit_registration(review):
    service, _, draft, path = review
    service.save(path, draft)
    reopened, _ = service.read(path)
    events = []
    before = service.workspace.registry.snapshot()
    result = service.revalidate(reopened, progress=lambda *row: events.append(row))
    assert service.workspace.registry.snapshot() == before
    assert len(result.preview.inspections) == 2 and result.declarations == draft.declarations
    assert result.selected_paths == draft.selected_paths and not result.held and not result.registry_changed
    assert events[-1][:2] == (2, 2) and result.retained_draft == draft
    selected = tuple(row for row in result.declarations if row.path in result.selected_paths)
    service.workspace.apply_index_selection(result.preview, selected)
    assert len(service.workspace.registry.snapshot()[0]["resources"]) == 1


def test_model_byte_progress_keeps_overall_units_in_files(review, monkeypatch):
    service, _, draft, _ = review
    inspect = module.inspect_model_resource
    def slow_file(path, *, should_cancel, progress):
        progress(2**20, 8 * 2**20, "Verifying selected model bytes")
        return inspect(path, should_cancel=should_cancel, progress=progress)
    monkeypatch.setattr(module, "inspect_model_resource", slow_file)
    events = []
    result = service.revalidate(draft, progress=lambda *event: events.append(event))
    detail = [event for event in events if "1.0 / 8.0 MiB" in event[2]]
    assert [event[:2] for event in detail] == [(0, 2), (1, 2)]
    assert all(draft.candidates[index].path.name in event[2] for index, event in enumerate(detail))
    assert all(total == 2 and 0 <= done <= total for done, total, _ in events)
    assert events[-1][:2] == (2, 2) and not result.held


def test_partial_registration_reconciles_exact_completed_choices_without_losing_remaining(review):
    service, preview, draft, _ = review
    service.workspace.apply_index_selection(preview, draft.declarations[:1])
    result = service.revalidate(draft)
    assert result.registry_changed and result.completed_paths == (draft.declarations[0].path,)
    assert len(result.preview.inspections) == 1
    assert result.retained_draft.candidates == (draft.candidates[1],)
    assert result.retained_draft.declarations == draft.declarations[1:]
    assert result.retained_draft.registry_token == service.workspace.registry.snapshot()[1]
    assert not result.retained_draft.selected_paths
    service.workspace.apply_index_selection(result.preview, result.declarations)
    assert len(service.workspace.registry.snapshot()[0]["resources"]) == 2
    final = service.revalidate(draft)
    assert len(final.completed_paths) == 2 and not final.preview.inspections


def test_import_choice_recheck_retains_exact_registered_files_for_later_plan_steps(review):
    service, preview, draft, _ = review
    service.workspace.apply_index_selection(preview, draft.declarations[:1])
    result = service.revalidate(draft, reconcile_registered=False)
    assert not result.completed_paths
    assert result.retained_draft.candidates == draft.candidates
    assert result.retained_draft.selected_paths == draft.selected_paths
    assert len(result.preview.inspections) == 2


def test_already_registered_different_user_declaration_stays_reviewable(review):
    service, preview, draft, _ = review
    service.workspace.apply_index_selection(preview, (replace(draft.declarations[0], family="Other family"),))
    result = service.revalidate(draft)
    assert not result.completed_paths and result.declarations == draft.declarations
    assert len(result.preview.inspections) == 2


@pytest.mark.parametrize("change", ["bytes", "missing"])
def test_changed_candidates_are_held_and_original_choices_remain_for_retry(review, change):
    service, _, draft, path = review
    service.save(path, draft)
    original = path.read_bytes()
    changed = draft.candidates[0].path
    if change == "bytes": changed.write_bytes(model_bytes(b"new!"))
    else: changed.unlink()
    result = service.revalidate(draft)
    assert len(result.held) == 1 and len(result.preview.inspections) == 1
    assert changed not in [row.path for row in result.preview.inspections]
    assert result.retained_draft == draft and path.read_bytes() == original
    assert result.retained_draft.selected_paths == draft.selected_paths


def test_explicit_revalidation_does_not_discover_new_folder_members(review, monkeypatch):
    service, _, draft, _ = review
    (draft.root / "unreviewed.safetensors").write_bytes(model_bytes(b"late"))
    monkeypatch.setattr(module.os, "scandir", lambda *a: pytest.fail("No directory discovery"))
    result = service.revalidate(draft)
    assert len(result.preview.inspections) == 2


def test_protected_saved_path_is_not_probed_on_reopen_and_blocks_before_model_reads(review, monkeypatch):
    service, _, draft, path = review
    service.save(path, draft)
    service.workspace.protected_roots = (draft.root,)
    reopened, _ = service.read(path)
    monkeypatch.setattr(module, "inspect_model_resource", lambda *a, **k: pytest.fail("Protected read"))
    with pytest.raises(ModelResourceError, match="separate"):
        service.revalidate(reopened)


def test_cancellation_keeps_saved_draft_and_choices(review):
    service, _, draft, path = review
    service.save(path, draft); original = path.read_bytes()
    with pytest.raises(InterruptedError): service.revalidate(draft, should_cancel=lambda: True)
    with pytest.raises(InterruptedError): service.save(path.with_name("cancelled.json"), draft, should_cancel=lambda: True)
    assert path.read_bytes() == original and not path.with_name("cancelled.json").exists()


def test_registry_change_during_revalidation_cannot_issue_preview(review, monkeypatch):
    service, _, draft, _ = review
    original = service.workspace.registry.snapshot
    calls = []
    def changed():
        value, token = original(); calls.append(token)
        return value, token if len(calls) == 1 else "f" * 64
    monkeypatch.setattr(service.workspace.registry, "snapshot", changed)
    with pytest.raises(ModelResourceError, match="registry changed"):
        service.revalidate(draft)


def test_save_same_opened_review_uses_exact_token_and_keeps_reopenable_backup(review):
    service, _, draft, path = review
    token = service.save(path, draft); original = path.read_bytes()
    changed = replace(draft, selected_paths=tuple(row.path for row in draft.candidates))
    new_token = service.save(path, changed, expected_digest=token)
    assert new_token != token and service.read(path) == (changed, new_token)
    backups = list(path.parent.glob("review.backup-*.json"))
    assert len(backups) == 1 and backups[0].read_bytes() == original
    assert service.read(backups[0])[0] == draft
    assert service.save(path, changed, expected_digest=new_token) == new_token
    assert len(list(path.parent.glob("review.backup-*.json"))) == 1


@pytest.mark.parametrize("token", [None, "f" * 64])
def test_existing_target_never_overwritten_without_exact_read_token(review, token):
    service, _, draft, path = review
    service.save(path, draft); original = path.read_bytes()
    with pytest.raises(ModelResourceError, match="already exists or changed"):
        service.save(path, replace(draft, selected_paths=()), expected_digest=token)
    assert path.read_bytes() == original and not list(path.parent.glob("review.backup-*.json"))


def test_failed_update_preserves_original_and_verified_backup(review, monkeypatch):
    service, _, draft, path = review
    token = service.save(path, draft); original = path.read_bytes()
    def fail(*args, **kwargs): raise OSError("Synthetic disk failure")
    monkeypatch.setattr(module, "atomic_verified_bytes", fail)
    with pytest.raises(ModelResourceError, match="retained backup"):
        service.save(path, replace(draft, selected_paths=()), expected_digest=token)
    assert path.read_bytes() == original
    backups = list(path.parent.glob("review.backup-*.json"))
    assert len(backups) == 1 and backups[0].read_bytes() == original


def test_external_edit_during_backup_is_not_overwritten(review, monkeypatch):
    service, _, draft, path = review
    token = service.save(path, draft)
    publish = module._publish_new
    def edit(*args, **kwargs):
        publish(*args, **kwargs)
        path.write_bytes(b"external changed draft")
    monkeypatch.setattr(module, "_publish_new", edit)
    with pytest.raises(ModelResourceError, match="changed while saving"):
        service.save(path, replace(draft, selected_paths=()), expected_digest=token)
    assert path.read_bytes() == b"external changed draft"


def test_failed_postpublication_verification_retains_both_reopenable_states(review, monkeypatch):
    service, _, draft, path = review
    token = service.save(path, draft)
    write = module.atomic_verified_bytes
    def uncertain(*args, **kwargs):
        write(*args, **kwargs)
        raise OSError("Synthetic failure after publication")
    monkeypatch.setattr(module, "atomic_verified_bytes", uncertain)
    changed = replace(draft, selected_paths=())
    with pytest.raises(ModelResourceError, match="retained backup"):
        service.save(path, changed, expected_digest=token)
    assert service.read(path)[0] == changed
    backup, = path.parent.glob("review.backup-*.json")
    assert service.read(backup)[0] == draft


def test_cancel_after_backup_preserves_opened_review(review, monkeypatch):
    service, _, draft, path = review
    token = service.save(path, draft); original = path.read_bytes()
    publish = module._publish_new
    cancelled = False
    def backed_up(*args, **kwargs):
        nonlocal cancelled
        publish(*args, **kwargs)
        cancelled = True
    monkeypatch.setattr(module, "_publish_new", backed_up)
    with pytest.raises(InterruptedError):
        service.save(path, replace(draft, selected_paths=()), expected_digest=token, should_cancel=lambda: cancelled)
    assert path.read_bytes() == original


def test_linked_output_is_rejected_without_reading_or_modifying_alias(review, monkeypatch):
    service, _, draft, path = review
    token = service.save(path, draft)
    alias = path.with_name("alias.json")
    os.link(path, alias)
    before = alias.read_bytes()
    monkeypatch.setattr(module, "_bounded_read", lambda *a, **k: pytest.fail("Linked draft bytes must not be read"))
    with pytest.raises(ModelResourceError, match="linked draft"):
        service.save(path, replace(draft, selected_paths=()), expected_digest=token)
    with pytest.raises(ModelResourceError, match="linked draft"):
        service.read(path)
    assert alias.read_bytes() == before


@pytest.mark.parametrize("change", ["schema", "extra", "duplicate_path", "duplicate_selection", "unknown_selection",
    "escape", "relative", "held_escape", "held_overlap", "declaration", "header", "bad_size"])
def test_malformed_saved_metadata_rejected_without_model_inspection(review, monkeypatch, change):
    service, _, draft, path = review
    service.save(path, draft)
    value = json.loads(path.read_bytes())
    if change == "schema": value["schema_version"] = 2
    elif change == "extra": value["execute"] = "untrusted"
    elif change == "duplicate_path": value["candidates"].append(value["candidates"][0])
    elif change == "duplicate_selection": value["selected_paths"] *= 2
    elif change == "unknown_selection": value["selected_paths"] = [str(draft.root / "missing.safetensors")]
    elif change == "escape": value["candidates"][0]["path"] = str(draft.root / ".." / "outside.safetensors")
    elif change == "relative": value["root"] = "relative"
    elif change == "held_escape": value["held"] = [["../outside", "Unknown"]]
    elif change == "held_overlap": value["held"] = [[str(draft.candidates[0].path.relative_to(draft.root)).upper(), "Contradictory"]]
    elif change == "declaration": value["declarations"][0]["role"] = "unsafe"
    elif change == "header": value["candidates"][0]["container"] = {"forged": "authority"}
    elif change == "bad_size": value["candidates"][0]["size"] = True
    path.write_text(json.dumps(value), encoding="utf-8")
    monkeypatch.setattr(module, "inspect_model_resource", lambda *a, **k: pytest.fail("No saved authority"))
    with pytest.raises(ModelResourceError): service.read(path)


@pytest.mark.parametrize("raw", [b'{"schema_version":1,"schema_version":1}', b'{"value":NaN}', b"invalid json"])
def test_invalid_json_and_duplicate_fields_rejected(review, raw):
    service, _, _, path = review
    path.write_bytes(raw)
    with pytest.raises(ModelResourceError): service.read(path)


def test_draft_bounds_apply_to_read_and_save(review, monkeypatch):
    service, _, draft, path = review
    service.save(path, draft)
    monkeypatch.setattr(module, "MAX_DRAFT_BYTES", 10)
    with pytest.raises(ModelResourceError, match="size limit"): service.read(path)
    with pytest.raises(ModelResourceError, match="size limit"): service.save(path.with_name("too-large.json"), draft)
    assert not path.with_name("too-large.json").exists()


def test_exact_duplicate_files_remain_separate_location_choices(review):
    service, _, draft, _ = review
    draft.candidates[1].path.write_bytes(draft.candidates[0].path.read_bytes())
    preview = service.workspace.preview_folder(draft.root)
    duplicated = service.capture(preview)
    assert len(duplicated.candidates) == 2
    assert duplicated.candidates[0].resource_id == duplicated.candidates[1].resource_id
