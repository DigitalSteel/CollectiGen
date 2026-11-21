"""Reviewed least-used preparation with real cache services and tiny synthetic files."""
from pathlib import Path
import os

import pytest

from core.background_jobs import BackgroundJobManager
from core.model_use_leases import cache_state
from qt_app.model_cache_dialog import ModelCacheDialog
from tests.test_model_cache_capacity import capacity_fixture
from tests.test_model_cache_ui import wait

pytestmark = pytest.mark.skipif(os.name != "nt", reason="Windows owned cache retirement")


@pytest.fixture
def qapp(qt_test_scope):
    return qt_test_scope.app


@pytest.fixture
def jobs():
    manager = BackgroundJobManager()
    yield manager
    manager.shutdown()


def capacity_dialog(scope, app, jobs, tmp_path, *, history=True, victims_needed=1):
    service, requirements, old = capacity_fixture(tmp_path, history=history, victims_needed=victims_needed)
    dialog = ModelCacheDialog(service.registry, jobs, tuple(r.resource_id for r in requirements.resources), service=service)
    scope.show(dialog, size=(1180, 960))
    wait(app, lambda: dialog._task is None)
    dialog.preview_requirements(requirements)
    wait(app, lambda: dialog._task is None)
    assert dialog._preview is not None, dialog.status.text()
    return dialog, service, requirements, old


def test_exact_victim_review_then_whole_set_preparation(qt_test_scope, qapp, jobs, tmp_path):
    dialog, service, requirements, old = capacity_dialog(qt_test_scope, qapp, jobs, tmp_path)
    text = dialog.capacity_details.toPlainText()
    assert str(old.bindings[0].path) in text and str(old.bindings[1].path) not in text
    assert "Recorded successes: 1" in text and "Archive originals remain" in text
    assert "Make Room" in dialog.apply_button.text() and dialog.apply_button.isEnabled()
    assert all(row.path.exists() for row in old.bindings)
    dialog.apply_button.click(); wait(qapp, lambda: dialog._task is None)
    result = dialog.outcomes[-1]
    assert result.status == "complete" and len(result.bindings) == len(requirements.resources)
    assert not old.bindings[0].path.exists() and old.bindings[1].path.exists()
    assert (tmp_path / "archive/model-0.safetensors").exists()
    assert dialog.prepared_operation_ids == (result.operation_id,)


def test_unknown_history_holds_action_even_when_incoming_files_are_valid(qt_test_scope, qapp, jobs, tmp_path):
    dialog, service, _, old = capacity_dialog(qt_test_scope, qapp, jobs, tmp_path, history=False)
    assert all(row.status == "copy" for row in dialog._preview.rows)
    assert not dialog.apply_button.isEnabled()
    assert "preparation held" in dialog.capacity_details.toPlainText()
    assert "history" in dialog.capacity_details.toPlainText().lower()
    before = service.registry.path.read_bytes()
    dialog._apply_prepare()
    assert service.registry.path.read_bytes() == before
    assert all(row.path.exists() for row in old.bindings)


def test_cancel_review_preserves_copies_and_new_choices_clear_victims(qt_test_scope, qapp, jobs, tmp_path):
    dialog, service, _, old = capacity_dialog(qt_test_scope, qapp, jobs, tmp_path)
    before = service.registry.path.read_bytes()
    dialog._choices_changed()
    assert dialog.capacity_details.isHidden() and not dialog.capacity_details.toPlainText()
    assert not dialog.apply_button.isEnabled() and dialog.apply_button.text() == "Prepare Reviewed Copies"
    dialog.reject()
    assert service.registry.path.read_bytes() == before
    assert all(row.path.exists() for row in old.bindings)


def test_partial_cleanup_reopens_exact_parent_and_finishes_same_review(qt_test_scope, qapp, jobs, tmp_path, monkeypatch):
    dialog, service, _, old = capacity_dialog(qt_test_scope, qapp, jobs, tmp_path, victims_needed=2)
    original = service._save; fired = []
    def interrupted(value, token):
        saved = original(value, token)
        if not fired and any(op.get("preparation_id") and len(op.get("retired", [])) == 1
                for op in cache_state(value)["operations"].values()):
            fired.append(True); raise OSError("Synthetic interrupted capacity cleanup")
        return saved
    monkeypatch.setattr(service, "_save", interrupted)
    dialog.apply_button.click(); wait(qapp, lambda: dialog._task is None)
    result = dialog.outcomes[-1]
    assert result.status == "recovery_required" and not dialog.prepared_operation_ids
    parent = cache_state(service.registry.snapshot()[0])["operations"][result.operation_id]
    monkeypatch.setattr(service, "_save", original)
    dialog.reject()
    reopened = ModelCacheDialog(service.registry, jobs, (), service=service)
    qt_test_scope.show(reopened, size=(1180, 960)); wait(qapp, lambda: reopened._task is None)
    reopened.operations.setCurrentIndex(reopened.operations.findData(parent["space_cleanup_id"]))
    reopened.inspect_recovery.click(); wait(qapp, lambda: reopened._task is None)
    assert reopened._recovery.operation_id == result.operation_id
    assert all(str(binding.path) in reopened.recovery_details.toPlainText() for binding in old.bindings)
    assert "not automatically restored" in reopened.recovery_details.toPlainText()
    reopened.recover_button.click(); wait(qapp, lambda: reopened._task is None)
    assert reopened.outcomes[-1].status == "complete"
    assert reopened.prepared_operation_ids == (result.operation_id,)


def anima_capacity_dialog(scope, app, jobs, tmp_path, patch):
    from core.model_cache import CacheResource, ModelCacheService, ModelRequirementSet
    from core.model_resource_registry import inspect_model_resource
    from core.model_storage_policy import save_policy
    from tests.test_model_cache import model_bytes, prepare, release
    from tests.test_model_cache_capacity import remember
    from tests.test_training_anima_cache_ui import ready_dialog
    dialog, service, _ = ready_dialog(scope, jobs, tmp_path, patch)
    archive = tmp_path / "old-model.safetensors"; archive.write_bytes(model_bytes(b"OLD!"))
    identity = service.registry.register(inspect_model_resource(archive), role="checkpoint", family="SDXL",
        expected_registry=service.registry.snapshot()[1])
    cache = ModelCacheService(service.registry)
    old = prepare(cache, ModelRequirementSet((CacheResource(identity, archive, "checkpoint", "SDXL"),)))
    assert old.status == "complete", old.message
    release(cache, old); remember(service.registry, identity, "previous-success")
    required = sum(row.bytes for row in dialog._cache_review.rows)
    save_policy(service.registry, {"automatic_cleanup": "least_used", "cache_limit_bytes": required},
        expected_registry=service.registry.snapshot()[1])
    dialog.preview_button.click(); wait(app, lambda: dialog._task is None)
    assert dialog._cache_review.ready, dialog.status.text()
    return dialog, old, archive


def test_anima_review_names_cleanup_before_protected_preparation(qt_test_scope, qapp, jobs, tmp_path, monkeypatch):
    dialog, old, archive = anima_capacity_dialog(qt_test_scope, qapp, jobs, tmp_path, monkeypatch)
    assert dialog._cache_review.capacity.victims
    assert "Fast copies to remove for this run: 1." in dialog.storage_cleanup_summary.text()
    assert "Make Room" in dialog.prepare_button.text()
    assert dialog.prepare_button.isEnabled()
    from qt_app.theme import apply_theme
    apply_theme(qapp, "dark"); qt_test_scope.settle(10)
    assert "Make Room" in dialog.prepare_button.text()
    dialog.prepare_button.click(); wait(qapp, lambda: dialog._task is None)
    assert dialog._prepared is not None, dialog.status.text()
    assert not old.bindings[0].path.exists() and archive.exists()
    assert all(Path(path).exists() for _, path in dialog._selection.resource_bindings)
    assert not dialog.start_button.isEnabled()
