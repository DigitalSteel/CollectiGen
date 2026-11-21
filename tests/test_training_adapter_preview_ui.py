from __future__ import annotations

from dataclasses import replace
from threading import Event, get_ident
import time

import pytest

from core.background_jobs import BackgroundJobManager
from core.training_adapter_preview import AdapterRequirement, SdScriptsSdxlLoraPreviewService
from training_adapter_fixtures import adapter_package


def wait(app, predicate):
    deadline = time.monotonic() + 6
    while not predicate() and time.monotonic() < deadline:
        app.processEvents(); time.sleep(.005)
    app.processEvents()
    assert predicate()


@pytest.fixture
def setup(monkeypatch, tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    jobs = BackgroundJobManager()
    result, registry, base = adapter_package(tmp_path)
    dialogs = []
    def create(service=None, availability=None, package=None):
        from qt_app.training_adapter_preview_dialog import TrainingAdapterPreviewDialog
        dialog = TrainingAdapterPreviewDialog(package or result.verification, registry, jobs,
            service=service, availability=availability)
        dialogs.append(dialog)
        dialog.show(); app.processEvents()
        return dialog
    yield app, jobs, result, registry, base, create
    for dialog in dialogs:
        dialog.reject()
    jobs.shutdown(); app.processEvents()


def test_package_result_exposes_review_only_for_valid_package(setup):
    from qt_app.training_package_dialog import TrainingPackageResultDialog
    _app, _jobs, result, *_ = setup
    dialog = TrainingPackageResultDialog(result)
    try:
        assert dialog.trainer_preview_button.isEnabled()
        dialog.trainer_preview_button.click()
        assert dialog.action == "trainer_preview"
    finally:
        dialog.reject()
    failed = TrainingPackageResultDialog(replace(result, verification=None, status="failed"))
    try:
        assert not failed.trainer_preview_button.isEnabled()
    finally:
        failed.reject()


def test_preview_admission_failure_leaves_retry_available(setup, monkeypatch):
    app, jobs, _result, _registry, _base, create = setup
    submit = jobs.submit_observed

    def refuse(*args, **kwargs):
        raise RuntimeError("Scoped background admission is paused for close.")

    monkeypatch.setattr(jobs, "submit_observed", refuse)
    dialog = create()
    wait(app, lambda: "could not start" in dialog.status.text())
    assert dialog.preview is None and dialog.update_button.isEnabled()
    assert not dialog.local_training_button.isEnabled()
    monkeypatch.setattr(jobs, "submit_observed", submit)
    dialog.update_button.click()
    wait(app, lambda: dialog.preview is not None)
    assert dialog.close()


def test_image_admission_failure_clears_loading_and_allows_retry(setup, monkeypatch):
    app, jobs, _result, _registry, _base, create = setup
    dialog = create()
    wait(app, lambda: dialog.preview is not None)
    submit = jobs.submit_observed

    def refuse(*args, **kwargs):
        raise RuntimeError("Scoped background admission is paused for close.")

    monkeypatch.setattr(jobs, "submit_observed", refuse)
    dialog.images.setCurrentItem(dialog.images.topLevelItem(0))
    assert dialog._image_task is None and dialog.update_button.isEnabled()
    assert "Image check could not start" in dialog.caption._text
    monkeypatch.setattr(jobs, "submit_observed", submit)
    dialog.update_button.click()
    wait(app, lambda: dialog.preview is not None)
    dialog.images.setCurrentItem(dialog.images.topLevelItem(0))
    wait(app, lambda: dialog.preview.images[0].caption in dialog.caption._text)
    assert dialog.close()


def test_review_reuses_exact_captions_and_stale_recipe_clears_all_proposals(setup):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    app, _jobs, _result, _registry, _base, create = setup
    dialog = create()
    wait(app, lambda: dialog._task is None)
    assert dialog.preview is not None, dialog.status.text()
    fingerprint = dialog.preview.fingerprint
    assert "Local training: unavailable" in dialog.summary.text()
    assert dialog.goal.text() == "Training goal: Teach hero"
    assert "2 training" in dialog.identity.text()
    assert "Machine fit and outcome are unmeasured" in dialog.attention.text()
    assert not dialog.readiness_details.isVisible()
    assert dialog.review_images_button.isVisible()
    dialog.all_checks_button.click()
    assert dialog.readiness_details.isVisible()
    assert dialog.preview.requirements[0].next_action in dialog.requirement_detail._text
    dialog.all_checks_button.click()
    assert not dialog.readiness_details.isVisible()
    dialog.images.setCurrentItem(dialog.images.topLevelItem(0))
    wait(app, lambda: dialog._image_task is None)
    assert dialog.preview.images[0].caption in dialog.caption._text
    dialog.setting_search.setText("max_tokens")
    assert dialog.settings.topLevelItemCount() == 1
    dialog.settings.setCurrentItem(dialog.settings.topLevelItem(0))
    assert "unsupported" in dialog.setting_detail._text
    dialog.tabs.setCurrentIndex(2); dialog.search.setFocus()
    QTest.keyClick(dialog.search, Qt.Key_Return)
    assert dialog.isVisible()
    dialog.rank.setValue(64)
    assert dialog.preview is None and not dialog.proposal_text._text
    assert not dialog.caption._text and dialog.images.topLevelItemCount() == 0
    assert not dialog.readiness_details.isVisible() and not dialog.review_images_button.isEnabled()
    dialog.update_button.click()
    wait(app, lambda: dialog._task is None)
    assert dialog.preview.fingerprint != fingerprint
    assert dialog.preview.recipe.rank == 64 and not dialog.preview.execution_ready


def test_local_preparation_requires_background_asset_validation_and_explicit_click(setup):
    from PySide6.QtWidgets import QDialog
    app, _jobs, result, _registry, _base, create = setup
    checked = []
    main_thread = get_ident()
    def available(package, recipe):
        checked.append((package, recipe, get_ident()))
        return {'profile': 'synthetic-qualified-assets'}
    dialog = create(availability=available)
    wait(app, lambda: dialog._task is None)
    assert checked and checked[0][0] is result.verification
    assert checked[0][1] == dialog.preview.recipe and checked[0][2] != main_thread
    assert dialog.local_training_button.isEnabled()
    assert dialog.action == '' and dialog.selected_recipe is None
    assert dialog.result() == QDialog.Rejected
    dialog.local_training_button.click()
    assert dialog.action == 'local_training'
    assert dialog.selected_recipe == checked[0][1]
    assert dialog.result() == QDialog.Accepted


def test_available_state_projects_only_next_checks_and_preserves_preview_facts(setup):
    app, _jobs, _result, _registry, _base, create = setup
    dialog = create(availability=lambda *_: {'profile': 'synthetic-qualified-assets'})
    wait(app, lambda: dialog._task is None)
    expected = {'base_compatibility_unverified', 'trainer_runtime_unverified',
        'tokenizers_unverified', 'geometry_unverified', 'dataset_schema_unverified',
        'offline_components_unverified', 'output_process_unqualified'}
    original = {row.code: row for row in dialog.preview.requirements}
    projected = {row.code: row for row in dialog._requirements}
    assert expected <= projected.keys()
    for code in expected:
        assert projected[code].code == original[code].code
        assert projected[code].reason == original[code].reason
        assert projected[code].next_action != original[code].next_action
        assert 'Prepare Local Training' in projected[code].next_action
        assert 'unverified' in projected[code].summary.casefold() or 'need' in projected[code].summary.casefold()
    assert projected['machine_fit_unmeasured'] == original['machine_fit_unmeasured']
    assert 'Machine fit and outcome are unmeasured' in dialog.attention.text()
    assert 'review the packaged images and exact captions' in dialog.overview_next.text()
    assert not dialog.readiness_details.isVisible()
    assert 'without checkpoint or resume settings' in dialog.recipe_note.text()
    assert 'separate checkpoint and recovery proposal' in dialog.recipe_note.text()
    first = dialog.requirements.topLevelItem(0)
    dialog.requirements.setCurrentItem(first)
    row = dialog._requirements[first.data(0, 0x0100)]
    assert row.next_action in dialog.requirement_detail._text
    assert original[row.code].next_action not in dialog.requirement_detail._text


def test_unavailable_assets_preserve_preview_and_manual_package_path(setup):
    app, _jobs, _result, _registry, _base, create = setup
    def unavailable(*_args):
        raise ValueError('Synthetic installed profile is missing')
    dialog = create(availability=unavailable)
    wait(app, lambda: dialog._task is None)
    assert dialog.preview is not None
    assert not dialog.local_training_button.isEnabled()
    assert dialog.action == '' and dialog.selected_recipe is None
    assert dialog._requirements == dialog.preview.requirements
    assert 'Synthetic installed profile is missing' in dialog.status.text()
    assert 'Synthetic installed profile is missing' in dialog.availability_note.text()
    assert 'manual package remains available' in dialog.status.text()


def test_unrecognized_caption_check_stays_visible_without_crowding_default(setup):
    app, _jobs, result, registry, _base, create = setup
    preview = SdScriptsSdxlLoraPreviewService().preview(result.verification, registry)
    extra = AdapterRequirement(
        'new_caption_review', 'Caption decision needs review',
        'Synthetic future adapter check.', 'Inspect the exact packaged caption.')
    class WithNewCheck:
        def preview(self, *_args, **_kwargs):
            return replace(preview, requirements=preview.requirements + (extra,))
    dialog = create(WithNewCheck(), availability=lambda *_: object())
    wait(app, lambda: dialog._task is None)
    assert 'Caption decision needs review' in dialog.attention.text()
    assert not dialog.readiness_details.isVisible()
    dialog.all_checks_button.click()
    assert dialog.readiness_details.isVisible()
    dialog.requirements.setCurrentItem(dialog.requirements.topLevelItem(
        dialog.requirements.topLevelItemCount() - 1))
    assert extra.reason in dialog.requirement_detail._text
    assert extra.next_action in dialog.requirement_detail._text


def test_changed_or_failed_refresh_invalidates_local_training_action(setup):
    app, _jobs, _result, _registry, _base, create = setup
    class Switch:
        fail = False
        def preview(self, package, registry, recipe, **kwargs):
            if self.fail: raise ValueError('Synthetic refreshed package changed')
            return SdScriptsSdxlLoraPreviewService().preview(package, registry, recipe, **kwargs)
    service = Switch()
    dialog = create(service=service, availability=lambda *_: object())
    wait(app, lambda: dialog._task is None)
    assert dialog.local_training_button.isEnabled()
    dialog.rank.setValue(64)
    assert dialog.preview is None and not dialog.local_training_button.isEnabled()
    assert dialog.action == '' and dialog.selected_recipe is None
    service.fail = True
    dialog.update_button.click(); wait(app, lambda: dialog._task is None)
    assert dialog.preview is None and not dialog.local_training_button.isEnabled()
    assert dialog.action == '' and dialog.selected_recipe is None


def test_invalid_recipe_and_changed_package_cannot_retain_a_valid_preview(setup):
    app, _jobs, result, _registry, _base, create = setup
    dialog = create()
    wait(app, lambda: dialog._task is None)
    dialog.alpha.setValue(100)
    dialog.update_button.click()
    assert dialog.preview is None and "alpha" in dialog.status.text()
    dialog.alpha.setValue(16)
    caption = result.destination / result.verification.manifest["package_plan"]["items"][0]["caption_path"]
    caption.write_text("changed synthetic caption", encoding="utf-8")
    dialog.update_button.click()
    wait(app, lambda: dialog._task is None)
    assert dialog.preview is None and "failed verification" in dialog.status.text()
    assert dialog.requirements.topLevelItemCount() == 0 and not dialog.proposal_text._text


def test_close_cancels_the_read_only_worker_without_late_result(setup):
    app, _jobs, _result, _registry, _base, create = setup
    started = Event()
    class SlowService:
        def preview(self, *args, should_cancel, **kwargs):
            started.set()
            deadline = time.monotonic() + 4
            while not should_cancel() and time.monotonic() < deadline:
                time.sleep(.005)
            assert should_cancel()
            raise InterruptedError("Synthetic cancellation")
    dialog = create(SlowService())
    wait(app, started.is_set)
    dialog.reject()
    wait(app, lambda: dialog._task is None and not dialog.isVisible())
    assert dialog.preview is None


def test_close_waits_for_selected_image_check_to_settle(setup, monkeypatch):
    from qt_app import training_adapter_preview_dialog

    app, _jobs, _result, _registry, _base, create = setup
    dialog = create()
    wait(app, lambda: dialog.preview is not None)
    started, cancelled, settle = Event(), Event(), Event()

    def hold_image(*args, should_cancel, **kwargs):
        started.set()
        deadline = time.monotonic() + 4
        while not should_cancel() and time.monotonic() < deadline:
            time.sleep(.005)
        assert should_cancel()
        cancelled.set()
        assert settle.wait(4)
        raise InterruptedError("Synthetic cancellation")

    monkeypatch.setattr(training_adapter_preview_dialog, "verified_adapter_image_path", hold_image)
    try:
        dialog.images.setCurrentItem(dialog.images.topLevelItem(0))
        wait(app, started.is_set)
        assert not dialog.close()
        wait(app, cancelled.is_set)
        dialog.rank.setValue(dialog.rank.value() + 1)
        assert dialog._image_task is not None
        assert dialog.isVisible() and "Stopping the read-only preview" in dialog.status.text()
    finally:
        settle.set()
    wait(app, lambda: dialog._image_task is None and not dialog.isVisible())


def test_ten_thousand_images_use_one_hundred_visible_rows_and_paged_exact_text(setup):
    app, _jobs, result, registry, _base, create = setup
    preview = SdScriptsSdxlLoraPreviewService().preview(result.verification, registry)
    long_caption = "😀"*20_000
    rows = tuple(replace(preview.images[0], stable_id=f"fixture-{n:05}", image_path=f"images/training/{n:05}.png", caption=long_caption) for n in range(10_000))
    large = replace(preview, images=rows)
    class Prepared:
        def preview(self, *args, **kwargs):
            return large
    dialog = create(Prepared())
    wait(app, lambda: dialog._task is None)
    assert dialog.images.topLevelItemCount() == 100
    dialog.next.click()
    assert dialog.images.topLevelItem(0).text(0).endswith("00100.png")
    dialog.search.setText("fixture-09999")
    assert dialog.images.topLevelItemCount() == 1
    dialog.images.setCurrentItem(dialog.images.topLevelItem(0))
    wait(app, lambda: dialog._image_task is None)
    assert "could not be rechecked" in dialog.caption._text
    # Paged text capacity is independent of the intentionally nonexistent
    # artifact paths in this 10,000-row projection fixture.
    dialog.caption.set_text(long_caption)
    assert "😀"*20_000 in dialog.caption._text
    assert len(dialog.caption.text.toPlainText()) < 5000
    assert dialog.caption.page.maximum() > 1
    dialog.search.clear()
    dialog.effect_filter.setCurrentIndex(dialog.effect_filter.findData("held"))
    assert len(dialog._filtered) == 10_000 and dialog.images.topLevelItemCount() == 100


def test_package_effect_review_filters_and_exact_details_use_existing_workspace(setup):
    app, _jobs, result, _registry, _base, create = setup
    root = result.destination.parent / "generated-effects"
    root.mkdir()
    package, registry, _ = adapter_package(root, count=4,
        image_specs=(("RGB",(1024,1024),"PNG"), ("RGB",(777,513),"PNG"),
            ("RGBA",(513,777),"PNG"), ("RGBA",(512,768),"PNG")),
        roles=("training","training","training","validation"))
    preview = SdScriptsSdxlLoraPreviewService().preview(package.verification, registry)
    class Prepared:
        def preview(self, *args, **kwargs):
            return preview
    dialog = create(Prepared(), package=package.verification)
    wait(app, lambda: dialog._task is None)
    assert dialog.width() <= 1920 and dialog.height() <= 1080
    assert dialog.review_images_button.text() == 'Review Images Needing Attention…'
    dialog.review_images_button.click()
    assert dialog.tabs.currentIndex() == 2
    assert dialog.effect_filter.currentData() == 'held'
    assert dialog.images.currentItem() is not None
    wait(app, lambda: dialog._image_task is None)
    assert 'Exact package caption' in dialog.caption._text
    first = dialog.images.currentItem().data(0, 0x0100)
    assert dialog.image_preview.visible_paths() == (package.destination / preview.images[first].image_path,)
    dialog.tabs.setCurrentIndex(2)
    dialog.effect_filter.setCurrentIndex(dialog.effect_filter.findData("held"))
    assert dialog.images.topLevelItemCount() == 2
    dialog.search.setText("transparency")
    assert dialog.images.topLevelItemCount() == 1
    item = dialog.images.topLevelItem(0)
    dialog.images.setCurrentItem(item)
    wait(app, lambda: dialog._image_task is None)
    selected = item.data(0, 0x0100)
    assert dialog.image_preview.visible_paths() == (package.destination / preview.images[selected].image_path,)
    assert "Transparency" in dialog.caption._text and "(0, 4, 1, 5)" in dialog.caption._text
    assert "prediction only" in dialog.caption._text and "not been run" in dialog.caption._text
    assert "Exact package caption" in dialog.caption._text and "pose_2" in dialog.caption._text
    dialog.search.setText("no matching package image")
    assert dialog.images.topLevelItemCount() == 0
    assert not dialog.caption._text and not dialog.image_preview.visible_paths()
    dialog.search.clear()
    dialog.effect_filter.setCurrentIndex(dialog.effect_filter.findData("reference_match"))
    assert dialog.images.topLevelItemCount() == 1
    assert dialog.images.topLevelItem(0).text(4) == "Reference match only"
    dialog.effect_filter.setCurrentIndex(dialog.effect_filter.findData("not_training"))
    assert dialog.images.topLevelItemCount() == 1 and dialog.images.topLevelItem(0).text(1) == "validation"
    dialog.images.setCurrentItem(dialog.images.topLevelItem(0))
    wait(app, lambda: dialog._image_task is None)
    assert "omitted from the training subset" in dialog.caption._text
    dialog.rank.setValue(64)
    assert dialog.preview is None and not dialog.caption._text and dialog.images.topLevelItemCount() == 0
    assert not dialog.image_preview.visible_paths()


def test_changed_packaged_image_is_not_presented_beside_old_caption(setup):
    app, _jobs, result, _registry, _base, create = setup
    dialog = create()
    wait(app, lambda: dialog._task is None)
    image = dialog.preview.images[0]
    target = result.destination / image.image_path
    target.write_bytes(target.read_bytes() + b"changed")
    dialog.tabs.setCurrentIndex(2)
    dialog.images.setCurrentItem(dialog.images.topLevelItem(0))
    wait(app, lambda: dialog._image_task is None)
    assert not dialog.image_preview.visible_paths()
    assert "changed" in dialog.image_preview.status.text().lower() or "changed" in dialog.image_preview.card_grid.empty_text.lower()
    assert image.caption not in dialog.caption._text
    assert "could not be rechecked" in dialog.caption._text
