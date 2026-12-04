"""Real-owner import integration with tiny synthetic safetensors only."""
from dataclasses import replace
import hashlib
import json
from pathlib import Path

import pytest

from core.model_import_actions import ImportActionEnvironment, RegistrationPort, AcquisitionPort, registration_effects, acquisition_effects
from core.model_import_plan import ImportPlan, ImportStep, ModelImportPlanService, ActionContext
from core.model_import_receipts import ImportReceiptStore
from core.model_resource_registry import ModelResourceRegistry
from core.model_scan_review import ModelScanReviewService, ScanReviewCandidate, ScanReviewDraft, _encode
from core.model_workspace import IndexDeclaration, preview_acquisition
from tests.test_model_workspace import model_bytes


@pytest.fixture
def owner(tmp_path):
    registry = ModelResourceRegistry(tmp_path / "registry.json")
    source = {"server_id": "synthetic", "source_revision": "pinned-test"}
    env = ImportActionEnvironment(registry, None, source_binding_reader=lambda: dict(source))
    service = ModelImportPlanService(ImportReceiptStore(tmp_path / "imports"),
        {"registration": RegistrationPort(env), "acquisition": AcquisitionPort(env)})
    return env, service, source


def registration(env, folder, *, depends_on=()):
    preview = env.workspace.preview_folder(folder)
    draft = ModelScanReviewService(env.workspace).capture(preview,
        declarations=tuple(IndexDeclaration(row.path, "lora", "SDXL") for row in preview.inspections),
        selected_paths=tuple(row.path for row in preview.inspections))
    choices = {"review": json.loads(_encode(draft))}
    return ImportStep("register", "registration", depends_on, choices, registration_effects(choices))


def approve(env, service, source, steps):
    review = service.review(ImportPlan(dict(source), env.registry.snapshot()[1], tuple(steps)))
    assert not any(row.status == "held" for row in review.steps), review
    return service.approve(review, confirmed=True)


def test_registration_review_apply_reopen_uses_real_owner_and_preserves_file(owner, tmp_path):
    env, service, source = owner
    models = tmp_path / "models"; models.mkdir()
    model = models / "one.safetensors"; model.write_bytes(model_bytes())
    step = registration(env, models)
    before = env.registry.snapshot()[1]
    approval = approve(env, service, source, [step])
    assert env.registry.snapshot()[1] == before
    result = service.execute(approval, confirmed=True)
    assert result.status == "completed", result
    receipt = result.steps[0].receipt
    assert receipt.evidence["canonical_reference"]["evidence"]["before_registry"] == before
    assert model.read_bytes() == model_bytes()
    reopened = ModelImportPlanService(service.receipts, service.ports)
    token = env.registry.snapshot()[1]
    assert reopened.read(approval).steps[0] == step
    assert reopened.resume(approval, confirmed=True).status == "completed"
    assert env.registry.snapshot()[1] == token


def test_registration_changed_file_after_approval_never_mutates_registry(owner, tmp_path):
    env, service, source = owner
    models = tmp_path / "models"; models.mkdir()
    model = models / "one.safetensors"; model.write_bytes(model_bytes())
    approval = approve(env, service, source, [registration(env, models)])
    token = env.registry.snapshot()[1]
    model.write_bytes(model_bytes()[:-1] + b"5")
    result = service.execute(approval, confirmed=True)
    assert result.status == "held" and env.registry.snapshot()[1] == token
    assert not service.receipts.events(approval)


def test_registration_callback_journal_failure_prevents_publication(owner, tmp_path, monkeypatch):
    env, service, source = owner
    models = tmp_path / "models"; models.mkdir()
    (models / "one.safetensors").write_bytes(model_bytes())
    approval = approve(env, service, source, [registration(env, models)])
    token = env.registry.snapshot()[1]
    original = service.receipts.append
    def append(identity, event, *args):
        if event == "started": raise OSError("synthetic receipt failure")
        return original(identity, event, *args)
    monkeypatch.setattr(service.receipts, "append", append)
    result = service.execute(approval, confirmed=True)
    assert result.status == "uncertain" and env.registry.snapshot()[1] == token
    assert service.resume(approval, confirmed=True).status == "held"


def download_steps(env, destination):
    raw = model_bytes(); sha = hashlib.sha256(raw).hexdigest()
    plan = preview_acquisition(provider="civitai", version="42", url="https://civitai.com/api/download/models/42",
        sha256=sha, size=len(raw), destination=destination, terms="Synthetic explicit terms")
    choices = {"plan": plan.receipt(), "role": "vae", "family": "SDXL"}
    download = ImportStep("download", "acquisition", (), choices, acquisition_effects(choices))
    draft = ScanReviewDraft(destination.parent, env.registry.snapshot()[1],
        (ScanReviewCandidate(destination, "sha256:" + sha, len(raw)),),
        (IndexDeclaration(destination, "vae", "SDXL"),), (destination,), ())
    registration_choice = {"review": json.loads(_encode(draft))}
    registered = ImportStep("register", "registration", ("download",), registration_choice, registration_effects(registration_choice))
    return download, registered


def test_exact_download_then_registration_and_resume_do_not_download_twice(owner, tmp_path):
    env, service, source = owner
    destination = tmp_path / "download.safetensors"
    calls = []
    def stream(url, should_cancel):
        calls.append(url); yield model_bytes()
    env.acquisition_stream = stream
    steps = download_steps(env, destination)
    review = service.review(ImportPlan(source, env.registry.snapshot()[1], steps))
    assert [row.status for row in review.steps] == ["ready", "waiting"]
    assert not destination.exists() and not calls
    approval = service.approve(review, confirmed=True)
    result = service.execute(approval, confirmed=True)
    assert result.status == "completed", result
    assert len(calls) == 1 and destination.read_bytes() == model_bytes()
    result = service.resume(approval, confirmed=True)
    assert result.status == "completed", result
    assert len(calls) == 1


def test_download_interruption_recovers_same_staged_owner_without_redownload(owner, tmp_path, monkeypatch):
    import core.model_workspace as workspace
    env, service, source = owner
    destination = tmp_path / "download.safetensors"
    env.acquisition_stream = lambda *_: iter([model_bytes()])
    steps = download_steps(env, destination)
    approval = approve(env, service, source, steps)
    original = workspace.os.link
    def interrupted(source_path, target, *args, **kwargs):
        if Path(target) == destination: raise OSError("synthetic publication interruption")
        return original(source_path, target, *args, **kwargs)
    monkeypatch.setattr(workspace.os, "link", interrupted)
    result = service.execute(approval, confirmed=True)
    assert result.status == "uncertain" and result.steps[0].receipt
    receipt = result.steps[0].receipt
    monkeypatch.setattr(workspace.os, "link", original)
    env.acquisition_stream = lambda *_: pytest.fail("recovery downloaded again")
    resumed = service.resume(approval, confirmed=True)
    assert resumed.status == "completed", resumed
    assert resumed.steps[0].receipt == receipt
    assert destination.read_bytes() == model_bytes()


def test_source_change_prevents_any_download(owner, tmp_path):
    env, service, source = owner
    steps = download_steps(env, tmp_path / "download.safetensors")
    approval = approve(env, service, source, steps)
    source["source_revision"] = "different"
    env.acquisition_stream = lambda *_: pytest.fail("changed source downloaded")
    assert service.execute(approval, confirmed=True).status == "held"
    assert not service.receipts.events(approval)


def test_cancel_before_first_action_leaves_all_pending(owner, tmp_path):
    env, service, source = owner
    approval = approve(env, service, source, download_steps(env, tmp_path / "download.safetensors"))
    result = service.execute(approval, confirmed=True, should_cancel=lambda: True)
    assert result.status == "cancelled" and all(row.status == "waiting" for row in result.steps)
    assert not service.receipts.events(approval)


def test_missing_or_changed_immutable_download_receipt_never_retries(owner, tmp_path):
    env, service, source = owner
    env.acquisition_stream = lambda *_: iter([model_bytes()])
    approval = approve(env, service, source, download_steps(env, tmp_path / "download.safetensors"))
    result = service.execute(approval, confirmed=True)
    assert result.status == "completed", result
    path = Path(result.steps[0].receipt.locator)
    path.write_bytes(path.read_bytes() + b" ")
    env.acquisition_stream = lambda *_: pytest.fail("changed receipt downloaded")
    assert service.resume(approval, confirmed=True).status == "held"


def test_managed_source_boundary_is_checked_before_model_inspection(owner, tmp_path, monkeypatch):
    import core.model_import_actions as actions
    env, _, source = owner
    folder = tmp_path / "managed"; folder.mkdir()
    path = folder / "one.safetensors"; path.write_bytes(model_bytes())
    step = registration(env, folder)
    guarded = ImportActionEnvironment(env.registry, None, managed_roots=(folder,), source_binding_reader=lambda: dict(source))
    monkeypatch.setattr(actions, "inspect_model_resource", lambda *_args, **_kwargs: pytest.fail("Managed source inspected"))
    with pytest.raises(RuntimeError):
        RegistrationPort(guarded).preview(step, ActionContext(source, env.registry.snapshot()[1]))


def test_changed_protected_boundaries_hold_before_file_inspection(owner, tmp_path, monkeypatch):
    import core.model_import_actions as actions
    env, _, source = owner
    folder = tmp_path / "models"; folder.mkdir()
    (folder / "one.safetensors").write_bytes(model_bytes())
    step = registration(env, folder)
    env.boundary_provider = lambda: ((folder,), ())
    monkeypatch.setattr(actions, "inspect_model_resource", lambda *_args, **_kwargs: pytest.fail("Newly protected source inspected"))
    with pytest.raises(RuntimeError, match="Protected"):
        RegistrationPort(env).preview(step, ActionContext(source, env.registry.snapshot()[1]))
