import json
from unittest.mock import Mock

import pytest
from PySide6.QtWidgets import QDialog

from core.model_resource_registry import ModelResourceRegistry
from core.model_usage import ModelUsageService
from core.onboarding import save_settings_verified
from core.settings import AppSettings
from qt_app import onboarding_dialog as module


def onboarding_usage_rig(tmp_path, monkeypatch, *, settings=None, reentry=False):
    dependencies = Mock()
    dependencies.components.return_value = []
    dependencies.capability_ready.return_value = False
    monkeypatch.setattr(module, "DependencyService", Mock(return_value=dependencies))
    monkeypatch.setattr(module.OnboardingDialog, "_detect_recommended_hardware", lambda self: None)
    errors = []
    monkeypatch.setattr(module.QMessageBox, "critical", lambda parent, title, text: errors.append((title, text)))
    service = ModelUsageService(ModelResourceRegistry(tmp_path / "model_resources.json"))
    if settings is not None:
        settings.ai_models_directory = str(tmp_path / "models")
    dialog = module.OnboardingDialog(settings or AppSettings(ai_models_directory=str(tmp_path / "models")),
        settings_path=tmp_path / "settings.json", usage_service=service, reentry=reentry)
    return dialog, service, errors


def finish(dialog):
    dialog.pages.setCurrentIndex(dialog.pages.count() - 1)
    dialog._page_changed()
    dialog.go_next()


def test_first_page_visible_optional_off_toggle_back_and_skip_do_not_enable(qt_test_scope, tmp_path, monkeypatch):
    dialog, service, _ = onboarding_usage_rig(tmp_path, monkeypatch)
    dialog.show()
    assert dialog.remember_model_use.isVisible() and not dialog.remember_model_use.isChecked()
    assert "No prompts, images or outputs" in dialog.model_usage_note.text()
    assert not service.registry.path.exists()
    dialog.remember_model_use.setChecked(True)
    assert not service.summary()["enabled"]
    dialog.go_next(); dialog.go_back()
    assert dialog.remember_model_use.isChecked() and not service.registry.path.exists()
    dialog.skip_for_now()
    restored = AppSettings.load(tmp_path / "settings.json")
    assert restored.onboarding_status == "skipped" and restored.onboarding_model_usage_choice is True
    assert not service.summary()["enabled"]
    reopened, _, _ = onboarding_usage_rig(tmp_path, monkeypatch, settings=restored, reentry=True)
    assert not reopened.remember_model_use.isChecked()
    reopened.done(QDialog.Rejected)


def test_pause_resumes_choice_as_draft_and_finish_persists_canonical_option(qt_test_scope, tmp_path, monkeypatch):
    dialog, service, _ = onboarding_usage_rig(tmp_path, monkeypatch)
    dialog.remember_model_use.setChecked(True); dialog.pause()
    restored = AppSettings.load(tmp_path / "settings.json")
    assert restored.onboarding_model_usage_choice is True and not service.summary()["enabled"]
    resumed, owner, errors = onboarding_usage_rig(tmp_path, monkeypatch, settings=restored)
    assert resumed.remember_model_use.isChecked()
    resumed.pages.setCurrentIndex(4); resumed._page_changed()
    assert "Remember Successful Model Use: On when you Finish" in resumed.review_text.toPlainText()
    finish(resumed)
    assert not errors and resumed.result() == QDialog.Accepted
    assert owner.summary()["enabled"] and owner.summary()["retained_successes"] == 0
    assert AppSettings.load(tmp_path / "settings.json").onboarding_status == "completed"


def test_declined_setup_and_legacy_reentry_preserve_existing_preference(qt_test_scope, tmp_path, monkeypatch):
    dialog, service, errors = onboarding_usage_rig(tmp_path, monkeypatch)
    finish(dialog)
    assert not errors and not service.summary()["enabled"] and not service.registry.path.exists()
    service.set_enabled(True)
    settings = AppSettings(onboarding_status="legacy", onboarding_model_usage_choice=False)
    legacy, owner, _ = onboarding_usage_rig(tmp_path, monkeypatch, settings=settings, reentry=True)
    assert legacy.remember_model_use.isChecked()
    legacy.remember_model_use.setChecked(False); legacy.skip_for_now()
    assert owner.summary()["enabled"]
    completed = AppSettings(onboarding_status="completed", onboarding_model_usage_choice=False)
    reopened, _, _ = onboarding_usage_rig(tmp_path, monkeypatch, settings=completed, reentry=True)
    assert reopened.remember_model_use.isChecked()
    reopened.reject()
    assert owner.summary()["enabled"]


def test_usage_save_failure_is_visible_retryable_and_does_not_mark_setup_complete(qt_test_scope, tmp_path, monkeypatch):
    dialog, service, errors = onboarding_usage_rig(tmp_path, monkeypatch)
    dialog.remember_model_use.setChecked(True)
    save = service.set_enabled
    monkeypatch.setattr(service, "set_enabled", lambda *args, **kwargs: (_ for _ in ()).throw(OSError("synthetic write failure")))
    finish(dialog)
    assert errors and "synthetic write failure" in errors[-1][1]
    assert not service.summary()["enabled"] and dialog.result() != QDialog.Accepted
    assert AppSettings.load(tmp_path / "settings.json").onboarding_status == "in_progress"
    monkeypatch.setattr(service, "set_enabled", save)
    finish(dialog)
    assert dialog.result() == QDialog.Accepted and service.summary()["enabled"]


def test_stale_external_setting_requires_review_again_then_finish(qt_test_scope, tmp_path, monkeypatch):
    dialog, service, errors = onboarding_usage_rig(tmp_path, monkeypatch)
    service.set_enabled(True)
    finish(dialog)
    assert dialog.result() != QDialog.Accepted and errors and service.summary()["enabled"]
    assert not dialog.remember_model_use.isChecked() and "Currently saved: On" in dialog.model_usage_note.text()
    finish(dialog)
    assert dialog.result() == QDialog.Accepted and not service.summary()["enabled"]


def test_final_checkpoint_failure_discloses_saved_preference_and_retry_is_idempotent(qt_test_scope, tmp_path, monkeypatch):
    dialog, service, errors = onboarding_usage_rig(tmp_path, monkeypatch)
    dialog.remember_model_use.setChecked(True)
    checkpoint = module.checkpoint_onboarding
    def fail_completed(settings, **kwargs):
        if kwargs["status"] == "completed":
            raise OSError("synthetic final checkpoint failure")
        return checkpoint(settings, **kwargs)
    monkeypatch.setattr(module, "checkpoint_onboarding", fail_completed)
    finish(dialog)
    assert service.summary()["enabled"] and dialog.result() != QDialog.Accepted
    assert "preference was saved" in errors[-1][1]
    before = service.summary()["registry_token"]
    monkeypatch.setattr(module, "checkpoint_onboarding", checkpoint)
    finish(dialog)
    assert dialog.result() == QDialog.Accepted and service.summary()["registry_token"] == before


def test_failed_preference_readback_cannot_silently_finish(qt_test_scope, tmp_path, monkeypatch):
    dialog, service, errors = onboarding_usage_rig(tmp_path, monkeypatch)
    dialog.remember_model_use.setChecked(True)
    summary = service.summary
    monkeypatch.setattr(service, "summary", lambda: (_ for _ in ()).throw(OSError("synthetic readback failure")))
    finish(dialog)
    assert errors and dialog.result() != QDialog.Accepted
    finish(dialog)
    assert dialog.result() != QDialog.Accepted and "previous save could not be verified" in errors[-1][1]
    monkeypatch.setattr(service, "summary", summary)
    dialog.model_usage_retry.click()
    finish(dialog)
    assert dialog.result() == QDialog.Accepted and summary()["enabled"]


def test_draft_shape_strict_roundtrip_and_legacy_default(tmp_path):
    assert AppSettings._from_bytes(b'{}').onboarding_model_usage_choice is None
    for choice in (None, False, True):
        settings = AppSettings(onboarding_model_usage_choice=choice)
        restored = save_settings_verified(settings, tmp_path / "settings.json")
        assert restored.onboarding_model_usage_choice is choice
    for invalid in (0, 1, "true", [], {}):
        with pytest.raises(TypeError, match="onboarding_model_usage_choice"):
            AppSettings._from_bytes(json.dumps({"onboarding_model_usage_choice": invalid}).encode())
