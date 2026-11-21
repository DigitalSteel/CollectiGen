from __future__ import annotations

from dataclasses import replace
from types import SimpleNamespace
from unittest.mock import Mock

from core.conflict_rules import ConflictRule, ConflictRuleEngine
from core.image_record import ImageRecord
from core.knowledge_relationships import (
    SCOPED_CONSTRAINT,
    KnowledgeRelationship,
    KnowledgeRelationshipRegistry,
    RelationshipEndpoint,
)
from core.relationship_evaluator import RelationshipEvaluator
from core.tag_database import TagDatabase


def _environment(tmp_path, monkeypatch, *, writable=True):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    import qt_app.conflict_review_dialog as module

    app = QApplication.instance() or QApplication([])
    monkeypatch.setattr(module, "USER_DATA_DIR", tmp_path / "user")
    knowledge = TagDatabase(tmp_path / "tags.json")
    safe = knowledge.add_known_tag("safe", category="rating")
    questionable = knowledge.add_known_tag("questionable", category="rating")
    knowledge.save()
    relationship = KnowledgeRelationship(
        "rating.contrary",
        SCOPED_CONSTRAINT,
        (
            RelationshipEndpoint("tag", safe.id, safe.display),
            RelationshipEndpoint("tag", questionable.id, questionable.display),
        ),
        directed=False,
        scope="image",
        label="Contrary Content Ratings",
        source="reviewed_fixture",
        layer="default",
        version=3,
    )
    engine = ConflictRuleEngine(
        (
            ConflictRule(
                "legacy-rating",
                [],
                scope="image",
                label=relationship.label,
                relationship_id=relationship.id,
                legacy_ids=("older-rating",),
            ),
        ),
        RelationshipEvaluator(
            KnowledgeRelationshipRegistry((relationship,), tags=knowledge)
        ),
    )
    image = tmp_path / "image.png"
    image.write_bytes(b"synthetic image")
    record = ImageRecord(image)
    record.annotation.sdxl_tags = [safe.display, questionable.display]
    record.modified = True
    record.save_sidecar(force=True, knowledge=knowledge)
    dataset = SimpleNamespace(
        images=[image],
        index=None,
        manager_for_path=lambda _path: object(),
        storage_availability=lambda _path: SimpleNamespace(
            ready_for_write=writable
        ),
    )
    state = SimpleNamespace(
        knowledge=knowledge,
        dataset=dataset,
        events=SimpleNamespace(publish=Mock()),
        begin_long_operation=Mock(return_value=(True, "")),
        update_long_operation=Mock(),
        finish_long_operation=Mock(),
        request_long_operation_cancel=Mock(return_value=True),
    )
    return app, module, state, engine, image, relationship


def test_prefilled_conflict_workspace_does_not_scan_on_open(tmp_path, monkeypatch):
    app, module, state, engine, image, relationship = _environment(
        tmp_path, monkeypatch
    )
    dialog = module.ConflictReviewDialog(
        state,
        scope={"image": str(image), "relationship_id": relationship.id},
        conflicts=engine,
    )
    dialog.show()
    app.processEvents()
    try:
        assert dialog.rule.currentData() == relationship.id
        assert dialog.scope.currentData() == "prefilled"
        assert "has not scanned or changed" in dialog.status.text()
        assert dialog.entries == []
        assert not state.begin_long_operation.called
    finally:
        dialog.close()
        app.processEvents()


def test_conflict_rule_chooser_is_bounded_searchable_and_disambiguates_labels(
    tmp_path, monkeypatch,
):
    app, module, state, _engine, _image, _relationship = _environment(
        tmp_path, monkeypatch
    )
    from qt_app.components import BoundedSearchableComboBox

    rules=[
        ConflictRule(
            f"rule-{index}",[f"left {index}",f"right {index}"],
            label="Contrary Values",
        )
        for index in range(30)
    ]
    dialog=module.ConflictReviewDialog(
        state,conflicts=ConflictRuleEngine(rules),
    )
    try:
        assert isinstance(dialog.rule,BoundedSearchableComboBox)
        assert dialog.rule.maxVisibleItems()==12
        assert dialog.rule.completer().maxVisibleItems()==12
        labels=[dialog.rule.itemText(index) for index in range(1,dialog.rule.count())]
        assert len(labels)==len(set(labels))==30
        assert "left 0, right 0" in labels[0]
        dialog.rule.completer().setCompletionPrefix("right 21")
        assert dialog.rule.completer().completionModel().rowCount()==1
    finally:
        dialog.close()
        app.processEvents()


def test_stale_rule_handoff_does_not_broaden_to_all_rules(tmp_path, monkeypatch):
    app, module, state, engine, _image, relationship = _environment(
        tmp_path, monkeypatch
    )
    dialog = module.ConflictReviewDialog(
        state,
        scope={"relationship_id": "removed.relationship"},
        conflicts=engine,
    )

    assert dialog.rule.currentData() == "__stale_rule__"
    assert not dialog.build_queue.isEnabled()
    assert "scope was not broadened" in dialog.status.text()

    dialog.rule.setCurrentIndex(dialog.rule.findData(relationship.id))
    assert dialog.rule.currentData() == relationship.id
    assert dialog.build_queue.isEnabled()
    assert "was not used" in dialog.status.text()
    dialog.close()
    app.processEvents()


def test_partially_stale_prefilled_scope_stops_complete_scan(
    tmp_path, monkeypatch,
):
    app, module, state, engine, image, relationship = _environment(
        tmp_path, monkeypatch
    )
    missing = tmp_path / "removed.png"
    dialog = module.ConflictReviewDialog(
        state,
        scope={
            "images": (str(image), str(missing)),
            "relationship_id": relationship.id,
        },
        conflicts=engine,
    )
    warning = Mock()
    monkeypatch.setattr(module.QMessageBox, "warning", warning)

    dialog.start_scan()

    assert warning.call_count == 1
    assert "1 of 2 prefilled image(s)" in dialog.status.text()
    assert not state.begin_long_operation.called
    dialog.close()
    app.processEvents()


def test_conflict_workspace_explains_authority_and_respects_read_only(
    tmp_path, monkeypatch,
):
    app, module, state, engine, image, relationship = _environment(
        tmp_path, monkeypatch, writable=False
    )
    dialog = module.ConflictReviewDialog(state, conflicts=engine)
    entry = dialog.service.build_queue((image,)).entries[0]
    dialog.entries = [
        replace(
            entry,
            accepted=True,
            accepted_reason="Reviewed image-specific exception.",
        )
    ]
    dialog._show_current()
    try:
        assert relationship.id in dialog.rule_authority.text()
        assert "reviewed_fixture / default" in dialog.rule_authority.text()
        assert "Exact involved SDXL Tags: safe, questionable" in dialog.owner_evidence.text()
        assert "Reviewed image-specific exception" in dialog.decision_history.text()
        assert "read-only" in dialog.decision_history.text()
        assert not dialog.reopen_button.isEnabled()
        assert not dialog.correct_button.isEnabled()
        assert not dialog.valid_button.isEnabled()
        assert dialog.rule_button.isEnabled()
    finally:
        dialog.close()
        app.processEvents()


def test_conflict_workspace_opens_exact_canonical_rule(tmp_path, monkeypatch):
    app, module, state, engine, image, relationship = _environment(
        tmp_path, monkeypatch
    )
    dialog = module.ConflictReviewDialog(state, conflicts=engine)
    dialog.entries = list(dialog.service.build_queue((image,)).entries)
    dialog._show_current()
    emitted = Mock()
    dialog.open_automation.connect(emitted)

    dialog.open_rule()

    emitted.assert_called_once_with(
        "conflicts.guided_checks",
        {
            "relationship_id": relationship.id,
            "rule_id": "legacy-rating",
            "origin": "review_center",
            "open_editor": True,
        },
    )
    assert dialog.result() == module.QDialog.Accepted
    dialog.close()
    app.processEvents()


def test_per_image_decision_removes_every_sibling_rule_match(tmp_path, monkeypatch):
    app, module, state, engine, image, relationship = _environment(
        tmp_path, monkeypatch
    )
    dialog = module.ConflictReviewDialog(state, conflicts=engine)
    entry = dialog.service.build_queue((image,)).entries[0]
    sibling = replace(
        entry,
        match_identity="second-owner-match",
        character_slot=2,
        owner_id="second-character",
    )
    unrelated = replace(
        entry,
        match_identity="unrelated-match",
        relationship_id="another.relationship",
    )
    dialog.entries = [entry, sibling, unrelated]
    dialog.position = 0

    dialog._decision_complete(
        SimpleNamespace(operation_id="visual-operation"), (entry,),
    )

    assert dialog.entries == [unrelated]
    assert dialog._last_position == 0
    dialog.close()
    app.processEvents()


def test_compatible_queue_selection_applies_one_reviewed_batch_reason(
    tmp_path, monkeypatch,
):
    app, module, state, engine, image, relationship = _environment(
        tmp_path, monkeypatch
    )
    second = tmp_path / "second.png"
    second.write_bytes(b"second synthetic image")
    copied = ImageRecord(second)
    copied.annotation.sdxl_tags = ["safe", "questionable"]
    copied.modified = True
    copied.save_sidecar(force=True, knowledge=state.knowledge)
    state.dataset.images.append(second)
    dialog = module.ConflictReviewDialog(state, conflicts=engine)
    dialog.entries = list(dialog.service.build_queue((image, second)).entries)
    dialog.position = 0
    dialog._refresh_queue_rows()
    dialog._show_current()
    dialog.queue.clearSelection()
    dialog.queue.topLevelItem(0).setSelected(True)
    dialog.queue.topLevelItem(1).setSelected(True)
    app.processEvents()
    decision = SimpleNamespace(operation_id="batch-operation")
    applied = Mock(return_value=decision)
    monkeypatch.setattr(dialog.service, "accept_exceptions", applied)
    monkeypatch.setattr(
        module.QInputDialog,
        "getMultiLineText",
        lambda *_args: ("One shared reviewed reason", True),
    )

    assert len(dialog.selected_entries()) == 2
    assert "Selected" in dialog.valid_button.text()
    assert dialog.valid_button.isEnabled()
    assert not dialog.correct_button.isEnabled()
    dialog.accept_exception()

    selected, reason = applied.call_args.args
    assert len(selected) == 2
    assert reason == "One shared reviewed reason"
    assert dialog.entries == []
    assert dialog._last_entries == selected
    dialog.close()
    app.processEvents()


def test_mixed_rule_selection_disables_shared_decisions(tmp_path, monkeypatch):
    app, module, state, engine, image, _relationship = _environment(
        tmp_path, monkeypatch
    )
    dialog = module.ConflictReviewDialog(state, conflicts=engine)
    entry = dialog.service.build_queue((image,)).entries[0]
    dialog.entries = [entry, replace(
        entry,
        match_identity="different-authority-match",
        relationship_id="another.relationship",
    )]
    dialog._refresh_queue_rows()
    dialog.queue.clearSelection()
    dialog.queue.topLevelItem(0).setSelected(True)
    dialog.queue.topLevelItem(1).setSelected(True)
    app.processEvents()

    assert "different canonical rules" in dialog.selection_summary.text()
    assert not dialog.valid_button.isEnabled()
    assert not dialog.defer_button.isEnabled()
    assert not dialog.rule_button.isEnabled()
    dialog.close()
    app.processEvents()


def test_footer_navigation_replaces_selection_with_displayed_finding(
    tmp_path, monkeypatch,
):
    app, module, state, engine, image, _relationship = _environment(
        tmp_path, monkeypatch
    )
    dialog = module.ConflictReviewDialog(state, conflicts=engine)
    first = dialog.service.build_queue((image,)).entries[0]
    second = replace(
        first,
        match_identity="different-authority-match",
        rule_id="other-rule",
        relationship_id="another.relationship",
        label="Other rule",
    )
    dialog.entries = [first, second]
    dialog.position = 0
    dialog._refresh_queue_rows()
    dialog.queue.clearSelection()
    dialog.queue.topLevelItem(0).setSelected(True)

    dialog.move_current(1)

    assert dialog.current_entry() == second
    assert dialog.selected_entries() == (second,)
    assert dialog.correct_button.isEnabled()
    assert dialog.rule_button.isEnabled()
    dialog.close()
    app.processEvents()


def test_review_center_stable_route_forwards_the_exact_scope():
    from qt_app.review_page import ReviewCenterPage

    scope = {"image": "sample.png", "relationship_id": "rating.contrary"}
    page = SimpleNamespace(open_conflict_review=Mock(return_value=True))

    assert ReviewCenterPage.open_function(
        page, "review.conflicts.guided_checks", scope
    )
    page.open_conflict_review.assert_called_once_with(scope=scope)
    assert not ReviewCenterPage.open_function(page, "unknown", scope)


def test_saved_changes_route_keeps_exact_partial_operation_after_navigation(tmp_path, monkeypatch):
    from core.conflict_review import ConflictReviewBatchDecisionResult, ConflictReviewDecisionItem
    app, module, state, engine, image, _ = _environment(tmp_path, monkeypatch)
    opener = Mock(return_value=object())
    dialog = module.ConflictReviewDialog(state, conflicts=engine, history_opener=opener)
    entry = dialog.service.build_queue((image,)).entries[0]
    other = replace(entry, image=tmp_path / "unprocessed.png", match_identity="other")
    dialog.entries = [entry, other]
    result = ConflictReviewBatchDecisionResult("", (image,), entry.relationship_id, "deferred",
        "a" * 32, (ConflictReviewDecisionItem(image, "complete", "version-one"),
        ConflictReviewDecisionItem(other.image, "interrupted", error="Recovery required")))
    monkeypatch.setattr(dialog.service, "undo", lambda *a: (_ for _ in ()).throw(AssertionError("Legacy undo")))
    dialog._decision_complete(result, (entry, other))
    assert dialog.entries == [other]
    assert dialog.undo.text() == "Review Saved Changes…"
    assert "Recovery required" in dialog.status.text()
    assert "predates that save" in dialog.decision_history.text()
    assert not dialog.valid_button.isEnabled() and not dialog.defer_button.isEnabled()
    assert dialog.correct_button.isEnabled() and dialog.correct_button.text() == "Review Image Recovery…"
    changed = [call.kwargs.get("image") for call in state.events.publish.call_args_list if call.args[0] == "image_data_changed"]
    assert changed == [str(image)]
    dialog.undo_last()
    opener.assert_called_once_with((image, other.image), "a" * 32)
    dialog.close(); app.processEvents()


def test_untracked_saved_decision_never_falls_back_to_blind_undo(tmp_path, monkeypatch):
    app, module, state, engine, image, _ = _environment(tmp_path, monkeypatch)
    dialog = module.ConflictReviewDialog(state, conflicts=engine)
    shown = Mock()
    monkeypatch.setattr(module.QMessageBox, "information", shown)
    monkeypatch.setattr(dialog.service, "undo", lambda *a: (_ for _ in ()).throw(AssertionError("Legacy undo")))
    dialog.undo_last()
    assert "no proven saved-history route" in shown.call_args.args[2]
    dialog.close(); app.processEvents()


def test_native_decision_freezes_scope_and_close_drains_worker(tmp_path, monkeypatch):
    from core.conflict_review import ConflictReviewBatchDecisionResult, ConflictReviewDecisionItem
    app, module, state, engine, image, _ = _environment(tmp_path, monkeypatch)
    operation = SimpleNamespace(operation_id="b" * 32)
    factory = Mock(return_value=operation)
    dialog = module.ConflictReviewDialog(state, conflicts=engine, history_operation_factory=factory)
    entry = dialog.service.build_queue((image,)).entries[0]
    dialog.entries = [entry]; dialog._refresh_queue_rows(); dialog._show_current()
    queued = []
    dialog.pool = SimpleNamespace(start=queued.append)
    result = ConflictReviewBatchDecisionResult("", (), entry.relationship_id, "deferred",
        operation.operation_id, (ConflictReviewDecisionItem(image, "not_processed"),), True)
    def apply(entries, **options):
        assert entries == (entry,)
        assert options["history_operation"] is operation
        assert options["should_cancel"]()
        return result
    finished = Mock(); dialog.background_work_finished.connect(finished)
    dialog.show()
    dialog._apply(apply, (entry,))
    factory.assert_called_once_with((image,))
    assert not dialog.undo.isEnabled() and not dialog.rule_button.isEnabled()
    dialog.reject()
    assert dialog.isVisible() and queued[0].is_cancelled()
    queued[0].run(); app.processEvents()
    assert dialog._scan_task is None and not dialog.isVisible()
    assert dialog._history_target == ((image,), operation.operation_id)
    assert dialog.entries == [entry]
    finished.assert_called_once()
    dialog.close(); app.processEvents()


def test_review_history_routes_exact_recovery_and_filters_completed_refresh(monkeypatch, tmp_path):
    import qt_app.review_page as module
    images = (tmp_path / "original.png",)
    page = SimpleNamespace(_conflict_history_restored=Mock(), edit_image_data=Mock())
    opened = Mock(return_value=object())
    monkeypatch.setattr(module, "open_history", opened)
    module.ReviewCenterPage._open_conflict_history(page, images, "c" * 32)
    assert opened.call_args.args == (page, images)
    assert opened.call_args.kwargs["operation_target"] == "c" * 32
    opened.call_args.kwargs["recovery_handler"](images[0])
    page.edit_image_data.emit.assert_called_once_with(str(images[0]))


def test_review_shutdown_retains_busy_history_and_conflict_workers(monkeypatch):
    import qt_app.review_page as module
    page = SimpleNamespace(_scan_task=None, _scan_kind="", _conflict_dialogs=[],
        _history_dialogs=[SimpleNamespace(_task=object(), reject=Mock())], background_work_finished=Mock())
    page.has_active_background_work=lambda: module.ReviewCenterPage.has_active_background_work(page)
    assert module.ReviewCenterPage.request_background_shutdown(page)
    page._history_dialogs[0].reject.assert_called_once()
    page._history_dialogs[0]._task=None
    conflict=SimpleNamespace(_scan_task=object(), reject=Mock())
    page._conflict_dialogs=[conflict]
    assert module.ReviewCenterPage.request_background_shutdown(page)
    conflict.reject.assert_called_once()


def test_review_conflict_launch_supplies_frozen_capture_and_releases_dialog(monkeypatch, tmp_path):
    import qt_app.review_page as module
    images = (tmp_path / "frozen.png",)
    capture = Mock(return_value=object())
    monkeypatch.setattr(module, "capture_operation", capture)
    page = SimpleNamespace(state=object(), characters=Mock(), categories=Mock(), tags=Mock(),
        refresh=Mock(), edit_image_data=Mock(), open_dataset_image=Mock(), open_automation=Mock(),
        force_ai_requested=Mock(), _open_conflict_history=Mock(), _emit_background_work_finished_if_idle=Mock())
    dialog = Mock()
    def create(state, parent, **kwargs):
        assert state is page.state and parent is page
        assert kwargs["history_opener"] is page._open_conflict_history
        kwargs["history_operation_factory"](images)
        return dialog
    monkeypatch.setattr(module, "ConflictReviewDialog", create)
    assert module.ReviewCenterPage.open_conflict_review(page, scope={"image":str(images[0])})
    capture.assert_called_once_with(page, images, operation_kind="conflict_review", reason="Reviewed per-image conflict decisions")
    assert page._conflict_dialogs == []
    dialog.deleteLater.assert_called_once()
