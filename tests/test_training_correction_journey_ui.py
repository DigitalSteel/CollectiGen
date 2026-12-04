from __future__ import annotations

import time
import pytest
from pathlib import Path
from dataclasses import replace
from types import MethodType, SimpleNamespace

from PIL import Image

from core import (
    AppSettings, CandidateOverride,CharacterDatabase,ImageRecord, LibraryImageIdentity, TagDatabase,
    TrainingCandidateSelectionService, TrainingGoal, TrainingPackageService,
    TrainingPermissionDisposition, TrainingPlanDraftStore,
)


def _app(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication

    return QApplication.instance() or QApplication([])


def _image(path: Path, tags, color) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (640, 768), color).save(path)
    record = ImageRecord(path)
    record.annotation.sdxl_tags = list(tags)
    record.modified = True
    record.save_sidecar(force=True)
    return path


def _wait(app, predicate, *, timeout: float = 8.0) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        app.processEvents()
        if predicate():
            return
        time.sleep(0.01)
    raise AssertionError("Timed out waiting for the synthetic training correction journey")


def _review_page(knowledge, identities):
    """Minimal DatasetPage collaborator; editor and refresh methods stay real."""
    from PySide6.QtCore import QThreadPool
    from PySide6.QtWidgets import QPushButton
    from qt_app.dataset_page import DatasetPage

    operations = []
    refreshed = []
    dataset = SimpleNamespace(
        index=None,
        identity_for_path=lambda path: identities.get(Path(path)),
    )
    state = SimpleNamespace(
        knowledge=knowledge,
        begin_long_operation=lambda *args: (operations.append(args) or (True, None)),
        finish_long_operation=lambda *_args: None,
        update_long_operation=lambda *_args: None,
    )
    page = SimpleNamespace(
        dataset=dataset,
        state=state,
        settings=AppSettings(),
        characters=None,
        categories=None,
        pool=QThreadPool(),
        _shutdown_requested=False,
        _training_candidate_task=None,
        _training_candidate_plan=None,
        _active_editor=None,
        _readiness_cache={},
        cancel_projection_button=QPushButton(),
        update_selection_controls=lambda: None,
        _storage_scope_ready=lambda *_args, **_kwargs: True,
        _storage_readable=lambda *_args, **_kwargs: True,
        _invalidate_inspection_cache=lambda *_args: None,
        _cache_record=lambda *_args, **_kwargs: None,
        _refresh_cached_workflow_state=lambda path: refreshed.append(Path(path)),
        _publish_editor_image_data_changed=lambda *_args, **_kwargs: None,
        edit_tag_requested=lambda *_args: None,
        create_tag_requested=lambda *_args: None,
    )
    page._run_data_editor_dialog = MethodType(DatasetPage._run_data_editor_dialog, page)
    return page, refreshed, operations


def test_training_review_corrects_descriptions_returns_and_preserves_exact_draft_scope(
    monkeypatch, tmp_path,record_property,
):
    """Exercise the live review handoff without a real library or package write."""
    app = _app(monkeypatch)
    from PySide6.QtCore import Qt, QTimer
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QDialog,QInputDialog
    from qt_app.image_data_editor import ImageDataEditor
    from qt_app.training_candidate_plan_dialog import TrainingCandidatePlanDialog
    from qt_app.training_candidate_review import TrainingCandidateReviewSession

    first = _image(tmp_path / "library" / "hero-portrait.png", ("hero","portrait","general"),"navy")
    second = _image(tmp_path / "library" / "hero-outdoors.png", ("hero","outdoors","general"),"green")
    identities = {
        first: LibraryImageIdentity("synthetic", first.name),
        second: LibraryImageIdentity("synthetic", second.name),
    }
    knowledge = TagDatabase(tmp_path / "tags.json")
    for value in ("hero","portrait","outdoors","general"):
        knowledge.add_known_tag(value,category="rating" if value=="general" else "uncategorized")
    knowledge.save()
    characters=CharacterDatabase(tmp_path/"characters"); characters.load()
    service = TrainingCandidateSelectionService(knowledge,characters)
    plan = service.plan(
        (first, second), TrainingGoal("Teach the synthetic hero",base_model_id="model:synthetic-base"),
        identities=identities, source_label="Explicit Dataset selection",
    )
    draft_store = TrainingPlanDraftStore(tmp_path / "drafts.json")
    plan=service.apply_overrides(plan,{identities[first].key:CandidateOverride("include","Retain this portrait.","holdout")})
    plan=service.apply_configuration(plan,replace(plan.configuration,repeats=3,override_reason="Deliberate synthetic exposure."))
    plan=service.apply_permission_disposition(plan,TrainingPermissionDisposition("proceed","Reviewed the synthetic scope.",True))
    original_draft=draft_store.save_plan(plan,"Synthetic hero").draft
    dialog = TrainingCandidatePlanDialog(plan, draft_store=draft_store,draft=original_draft,can_fix=True)
    page, refreshed_paths, operations = _review_page(knowledge, identities)
    page.characters=characters
    session = TrainingCandidateReviewSession(page, dialog)
    page._training_candidate_plan = plan

    saved = {"editor": False,"attempted":False}
    source_bytes={path:path.read_bytes() for path in (first,second)}
    errors=[]
    deadline=time.monotonic()+12
    driver=QTimer(); driver.setInterval(25)
    watchdog=QTimer(); watchdog.setSingleShot(True)

    def abort_modal():
        errors.append("Timed out inside the canonical editor journey")
        for widget in QApplication.topLevelWidgets():
            if isinstance(widget,QDialog) and widget is not dialog and widget.isVisible():
                widget.done(QDialog.Rejected)

    watchdog.timeout.connect(abort_modal)

    def save_editor():
        if time.monotonic()>deadline:
            errors.append("Timed out inside the canonical editor journey")
            driver.stop()
            for widget in QApplication.topLevelWidgets():
                if isinstance(widget,QDialog) and widget is not dialog and widget.isVisible():
                    widget.done(QDialog.Rejected)
            return
        editor = next(
            (widget for widget in QApplication.topLevelWidgets()
             if isinstance(widget, ImageDataEditor) and widget.isVisible()),
            None,
        )
        if editor is None:
            return
        if saved["attempted"]:return
        saved["attempted"]=True
        editor.prose.setPlainText("A synthetic hero stands outdoors in a blue coat.")
        editor.save_button.click()
        saved["editor"] = editor.persisted_changes
        if not saved["editor"]:
            errors.append(editor.save_status.text() or "Canonical editor did not save")
            editor.done(QDialog.Rejected)
        driver.stop()

    try:
        dialog.show()
        _wait(app, lambda: dialog.isVisible() and dialog.tree.topLevelItemCount() == 2)

        # Real keyboard input narrows the frozen plan to an exact candidate.
        QTest.keyClicks(dialog.candidate_search, "outdoors")
        QTest.keyClick(dialog.candidate_search, Qt.Key_Return)
        _wait(app, lambda: dialog.tree.topLevelItemCount() == 1)
        selected = dialog._selected_candidate()
        assert selected is not None and selected.stable_id == identities[second].key
        frozen_scope = dialog.plan.frozen_scope
        scope_fingerprint = dialog.plan.scope_fingerprint
        assert dialog.isVisible(),"Search Enter closed the training review"
        assert dialog.fix_candidate_button.isEnabled(),dialog.fix_candidate_button.text()

        # The actual review button opens the canonical editor. The timer only supplies
        # the otherwise-interactive text entry and Save click.
        driver.timeout.connect(save_editor); driver.start()
        watchdog.start(12000)
        started=time.perf_counter()
        dialog.fix_candidate_button.click()
        feedback_ms=(time.perf_counter()-started)*1000
        assert dialog._review_busy and feedback_ms<250
        record_property("input_to_progress_ms",feedback_ms)
        _wait(app, lambda: saved["editor"] or errors or (dialog._refresh_required and session.task is None))
        assert saved["editor"],dialog.refresh_status.text()
        assert not errors,errors
        watchdog.stop()
        _wait(app, lambda: dialog.plan is not plan and not dialog._refresh_required)
        record_property("automated_correction_return_seconds",time.perf_counter()-started)

        assert refreshed_paths == [second]
        assert operations
        assert ImageRecord(second).annotation.plain_language == [
            "A synthetic hero stands outdoors in a blue coat."
        ]
        assert {path:path.read_bytes() for path in (first,second)}==source_bytes
        assert not second.with_suffix(".txt").exists()
        assert dialog.plan.frozen_scope == frozen_scope
        assert dialog.plan.scope_fingerprint == scope_fingerprint
        assert dialog._selected_candidate().stable_id == identities[second].key
        assert dialog.draft is original_draft
        assert dialog.plan.candidates[0].user_override
        assert dialog.plan.candidates[0].role=="holdout"
        assert dialog.plan.configuration==plan.configuration
        assert dialog.plan.permission_disposition==plan.permission_disposition

        # Save through the dialog's real store path; only the text prompt is supplied.
        monkeypatch.setattr(QInputDialog, "getText", lambda *_args, **_kwargs: ("Synthetic hero", True))
        dialog.save_draft_button.click()
        _wait(app, lambda: len(draft_store.all_drafts()) == 1)
        draft = draft_store.all_drafts()[0]
        assert draft.draft_id==original_draft.draft_id
        assert draft.plan_manifest["selection_scope"]["scope_fingerprint"] == scope_fingerprint

        ready = TrainingCandidateSelectionService.apply_permission_disposition(
            dialog.plan,
            TrainingPermissionDisposition("proceed", "Reviewed synthetic scope.", True),
        )
        package = TrainingPackageService(knowledge,characters).preview(ready, tmp_path / "package-preview")
        assert package.ready,[issue.summary for issue in package.issues]
        assert package.destination == tmp_path / "package-preview"
        assert not (tmp_path / "package-preview").exists()
    finally:
        driver.stop()
        watchdog.stop()
        session.cancel()
        page.pool.waitForDone(5000)
        app.processEvents()
        dialog.close()
        app.processEvents()


@pytest.mark.parametrize("scope_kind",("selected","matching"))
def test_dataset_search_selection_hands_exact_scope_to_training_review(monkeypatch,tmp_path,record_property,scope_kind):
    """Drive real Dataset inputs and its background planner; supply only modal inputs."""
    app=_app(monkeypatch)
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QDialog
    from core import AppState,LibraryProfile,LibraryProfileRegistry,LibraryRole
    import qt_app.dataset_page as module
    from qt_app.training_candidate_plan_dialog import TrainingCandidatePlanDialog

    root=tmp_path/"library"
    first=_image(root/"hero-portrait.png",("hero","general"),"blue")
    second=_image(root/"other-outdoors.png",("other","general"),"green")
    heroes=[first]
    if scope_kind=="matching":
        heroes.extend(_image(root/f"hero-{index:02}.png",("hero","general"),"blue") for index in range(12))
    knowledge=TagDatabase(tmp_path/"knowledge.json")
    for value in ("hero","other","general"):
        knowledge.add_known_tag(value,category="rating" if value=="general" else "uncategorized")
    knowledge.save()
    profile=LibraryProfile.create("Synthetic journey",root,LibraryRole.LOCAL_ONLY)
    settings=AppSettings()
    settings.gallery_page_size=12
    settings.set_library_registry(LibraryProfileRegistry((profile,)),active_library_id=profile.stable_id)
    state=AppState(settings=settings,knowledge=knowledge)
    manager=state.dataset.manager(profile.stable_id)
    manager.inventory(root); manager.analyze()
    state.dataset.set_library_availability(profile.stable_id,"current")
    page=module.DatasetPage(state,defer_expensive_initialization=True)
    captured=[]

    class Review(TrainingCandidatePlanDialog):
        def exec(self):
            self.show()
            captured.append(self)
            return QDialog.Rejected

    def enter_goal(dialog):
        from qt_app.training_candidate_plan_dialog import TrainingScopeKind
        kind=TrainingScopeKind(scope_kind)
        dialog.scope_choice.setCurrentIndex(dialog.scope_choice.findData(kind))
        assert dialog.selected_scope_kind()==kind
        assert dialog.scope_choice.currentText()==(
            "Matching Results (13)" if scope_kind=="matching" else "Selected Images (1)"
        )
        dialog.goal_text.setText("Teach the synthetic hero")
        dialog.base_model_id.setText("model:synthetic-base")
        assert dialog.continue_button.isEnabled()
        return QDialog.Accepted

    monkeypatch.setattr(module,"TrainingCandidatePlanDialog",Review)
    monkeypatch.setattr(module.TrainingCandidateGoalDialog,"exec",enter_goal)
    try:
        page.resize(1600,900); page.show(); page.set_dataset(state.dataset)
        _wait(app,lambda:page._filter_state_task is None)
        QTest.mouseClick(page.stage_tabs,Qt.LeftButton,pos=page.stage_tabs.tabRect(1).center())
        _wait(app,lambda:set(page.filtered)=={*heroes,second})
        started=time.perf_counter()
        QTest.keyClicks(page.search,"hero")
        _wait(app,lambda:(
            set(page.filtered)==set(heroes)
            and page._dataset_search_results_ready()
        ))
        if scope_kind=="matching":
            _wait(app,lambda:len(page.cards)==12)
        search_ms=(time.perf_counter()-started)*1000
        assert search_ms<1000
        record_property("search_to_usable_ms",search_ms)
        if scope_kind=="selected":
            QTest.mouseClick(page.select_all_button,Qt.LeftButton)
            assert page.selected_paths()==[first]
        else:
            assert len(page.cards)==12
            assert not page.selected_paths()
        before=tuple(page.selected_paths())
        expected=before if scope_kind=="selected" else tuple(page.filtered)
        action=page.plan_training_scope_action
        assert action.isEnabled()
        started=time.perf_counter()
        action.trigger()
        _wait(app,lambda:bool(captured),timeout=15)
        record_property("selection_to_plan_seconds",time.perf_counter()-started)
        review=captured[0]
        assert tuple(candidate.image for candidate in review.plan.candidates)==expected
        assert tuple(candidate.stable_id for candidate in review.plan.candidates)==tuple(
            state.dataset.identity_for_path(path).key for path in expected
        )
        assert tuple(page.selected_paths())==before
        assert page.search.text()=="hero"
        assert review._can_fix and review.fix_candidate_button.isEnabled()
    finally:
        for review in captured:review.close()
        page.request_background_shutdown()
        page.pool.waitForDone(5000)
        page.close(); app.processEvents()
        state.shutdown_background_jobs(wait=True)
