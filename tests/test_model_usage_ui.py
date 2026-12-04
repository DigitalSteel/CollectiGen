"""Synthetic preference, placement and parent lifecycle checks; no model reads."""
from threading import Event
import time

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest

from core.background_jobs import BackgroundJobManager
from core.model_resource_registry import ModelResourceRegistry
from core.model_usage import ModelUsageService
from qt_app.model_usage_dialog import ModelUsageDialog
from tests.test_model_storage_recommendations import synthetic_placement_snapshot
from tests.test_model_usage import usage_rig


def wait(scope, predicate):
    deadline = time.monotonic() + 8
    while not predicate() and time.monotonic() < deadline:
        scope.settle(2); time.sleep(.005)
    assert predicate()


@pytest.fixture
def jobs():
    manager = BackgroundJobManager()
    yield manager
    manager.shutdown()


def show(scope, jobs, registry, **kwargs):
    dialog = ModelUsageDialog(registry, jobs, **kwargs)
    scope.show(dialog, size=(1200, 840))
    wait(scope, lambda: dialog._task is None)
    assert dialog._summary is not None, dialog.status.text()
    return dialog


def choose_task(dialog, name):
    index = next(index for index in range(dialog.tasks.count()) if dialog.tasks.tabText(index) == name)
    QTest.mouseClick(dialog.tasks.tabBar(), Qt.LeftButton, pos=dialog.tasks.tabBar().tabRect(index).center())
    assert dialog.tasks.currentIndex() == index


def test_opening_toggling_and_review_are_readonly_then_confirm_survives_reopen(qt_test_scope, jobs, tmp_path):
    registry = ModelResourceRegistry(tmp_path / "profile/models.json")
    dialog = show(qt_test_scope, jobs, registry)
    assert not registry.path.exists() and not dialog.remember.isChecked()
    assert not dialog.details_toggle.isEnabled()
    choose_task(dialog, "Successful-use History")
    assert not dialog.review_reset.isVisible()
    dialog.remember.setChecked(True); dialog.review_setting.click()
    assert "Off → On" in dialog.preference_review.toPlainText()
    assert not registry.path.exists()
    dialog.confirm.click(); wait(qt_test_scope, lambda: dialog._task is None)
    assert ModelUsageService(registry).summary()["enabled"]
    dialog.reject()
    reopened = show(qt_test_scope, jobs, registry)
    assert reopened.remember.isChecked()


def test_stale_review_cannot_overwrite_a_changed_preference(qt_test_scope, jobs, tmp_path):
    registry = ModelResourceRegistry(tmp_path / "models.json")
    dialog = show(qt_test_scope, jobs, registry)
    choose_task(dialog, "Successful-use History")
    dialog.remember.setChecked(True); dialog.review_setting.click()
    ModelUsageService(registry).set_enabled(True)
    ModelUsageService(registry).set_enabled(False)
    dialog.confirm.click(); wait(qt_test_scope, lambda: dialog._task is None)
    assert not ModelUsageService(registry).summary()["enabled"]
    assert not dialog.confirm.isEnabled()


def test_reset_is_separate_review_and_late_success_cannot_restore_it(qt_test_scope, jobs, tmp_path):
    rig = usage_rig(tmp_path)
    admitted, proof = rig.execution()
    dialog = show(qt_test_scope, jobs, rig.registry, service=rig.service)
    choose_task(dialog, "Successful-use History")
    assert dialog.review_reset.isVisible()
    dialog.review_reset.click()
    assert "Tracking stays On" in dialog.preference_review.toPlainText()
    dialog.confirm.click(); wait(qt_test_scope, lambda: dialog._task is None)
    assert rig.service.record_success(admitted, proof)["state"] == "stale"
    assert rig.service.summary()["retained_successes"] == 0


def test_complete_set_measurement_and_prepare_are_advisory(qt_test_scope, jobs, tmp_path):
    registry = ModelResourceRegistry(tmp_path / "models.json")
    registry._save(synthetic_placement_snapshot(tmp_path), registry.snapshot()[1])
    before = registry.path.read_bytes(); calls = []
    dialog = show(qt_test_scope, jobs, registry, space_reader=lambda state: calls.append(state) or 175)
    assert not calls
    item = dialog.rows.topLevelItem(0); dialog.rows.setCurrentItem(item)
    assert item.text(3) == "Needs review"
    dialog.measure.click(); wait(qt_test_scope, lambda: dialog._task is None)
    item = dialog.rows.topLevelItem(0); dialog.rows.setCurrentItem(item)
    assert item.text(3) == "Consider Fast storage" and item.text(4) == "150 bytes"
    assert "Complete companion set known: Yes" in dialog.details.toPlainText()
    emitted = []; dialog.prepare_requested.connect(emitted.append); dialog.prepare.click()
    assert len(emitted) == 1 and len(calls) == 1
    assert registry.path.read_bytes() == before and not (tmp_path / "fast").exists()


def test_parent_close_waits_for_reader_and_continues_once(qt_test_scope, jobs, tmp_path):
    registry = ModelResourceRegistry(tmp_path / "models.json")
    service = ModelUsageService(registry)
    entered, release = Event(), Event()
    original = service.summary
    def blocked():
        entered.set(); release.wait(5); return original()
    service.summary = blocked
    dialog = ModelUsageDialog(registry, jobs, service=service)
    qt_test_scope.show(dialog, size=(1200, 840))
    wait(qt_test_scope, entered.is_set)
    continued = []
    assert not dialog.request_parent_close(lambda: continued.append(True))
    assert dialog.isVisible() and dialog.parent_closing
    release.set(); wait(qt_test_scope, lambda: not dialog.isVisible())
    assert continued == [True] and dialog._task is None


def test_keep_warm_reviews_complete_companions_and_can_return_to_inheritance(qt_test_scope, jobs, tmp_path):
    from core.model_storage_policy import load_policy
    registry = ModelResourceRegistry(tmp_path / "models.json")
    registry._save(synthetic_placement_snapshot(tmp_path), registry.snapshot()[1])
    before = registry.path.read_bytes()
    dialog = show(qt_test_scope, jobs, registry)
    dialog.rows.setCurrentItem(dialog.rows.topLevelItem(0))
    dialog.retention.setCurrentIndex(dialog.retention.findData("keep_fast"))
    dialog.review_retention.click()
    assert "Synthetic text_encoder" in dialog.preference_review.toPlainText()
    assert registry.path.read_bytes() == before
    dialog.confirm.click(); wait(qt_test_scope, lambda: dialog._task is None)
    policies = dict(load_policy(registry.snapshot()[0]["workspace"]).resource_policies)
    assert len(policies) == 3 and set(policies.values()) == {"keep_fast"}
    assert not (tmp_path / "fast").exists()
    dialog.rows.setCurrentItem(dialog.rows.topLevelItem(0))
    dialog.retention.setCurrentIndex(dialog.retention.findData("inherit"))
    dialog.review_retention.click(); dialog.confirm.click()
    wait(qt_test_scope, lambda: dialog._task is None)
    assert not load_policy(registry.snapshot()[0]["workspace"]).resource_policies


def test_task_switch_keeps_retention_review_and_other_unsaved_tracking_choice(qt_test_scope, jobs, tmp_path):
    from core.model_storage_policy import load_policy
    registry = ModelResourceRegistry(tmp_path / "models.json")
    registry._save(synthetic_placement_snapshot(tmp_path), registry.snapshot()[1])
    dialog = show(qt_test_scope, jobs, registry)
    dialog.rows.setCurrentItem(dialog.rows.topLevelItem(0))
    dialog.retention.setCurrentIndex(dialog.retention.findData("keep_fast"))
    dialog.review_retention.click()
    assert dialog.confirm.isVisible() and "Synthetic text_encoder" in dialog.preference_review.toPlainText()
    choose_task(dialog, "Successful-use History")
    assert not dialog.confirm.isVisible() and not dialog.review_setting.isEnabled()
    dialog.remember.setChecked(True)
    assert not ModelUsageService(registry).summary()["enabled"]
    choose_task(dialog, "Placement and Retention")
    assert dialog.confirm.isVisible() and dialog.confirm.isEnabled()
    dialog.confirm.click(); wait(qt_test_scope, lambda: dialog._task is None)
    assert not dialog.confirm.isVisible()
    assert dialog.rows.currentItem() is not None
    assert dialog.retention.currentData() == "keep_fast"
    assert dialog.remember.isChecked() and not ModelUsageService(registry).summary()["enabled"]
    policies = dict(load_policy(registry.snapshot()[0]["workspace"]).resource_policies)
    assert len(policies) == 3 and set(policies.values()) == {"keep_fast"}
    choose_task(dialog, "Successful-use History")
    dialog.review_setting.click()
    assert dialog.confirm.isVisible() and "Off → On" in dialog.preference_review.toPlainText()
    dialog.confirm.click(); wait(qt_test_scope, lambda: dialog._task is None)
    assert ModelUsageService(registry).summary()["enabled"]
    dialog.reject()
    reopened = show(qt_test_scope, jobs, registry)
    assert reopened.rows.topLevelItemCount() > 0
    choose_task(reopened, "Successful-use History")
    assert reopened.remember.isChecked()


def test_discard_review_preserves_draft_without_writing(qt_test_scope, jobs, tmp_path):
    registry = ModelResourceRegistry(tmp_path / "models.json")
    registry._save(synthetic_placement_snapshot(tmp_path), registry.snapshot()[1])
    before = registry.path.read_bytes()
    dialog = show(qt_test_scope, jobs, registry)
    dialog.rows.setCurrentItem(dialog.rows.topLevelItem(0))
    dialog.retention.setCurrentIndex(dialog.retention.findData("keep_fast"))
    dialog.review_retention.click()
    assert dialog.discard_review.isVisible()
    dialog.discard_review.click()
    assert not dialog.confirm.isVisible() and dialog.retention.currentData() == "keep_fast"
    assert registry.path.read_bytes() == before
