"""Remove Everywhere captures exact image work before global Tag retirement."""
from pathlib import Path
from types import SimpleNamespace

import pytest

from core import ImageRecord, ImageTagRemovalService, OperationJournal
from core.history_workflow import HistoryCaptureOperation
from test_history_workflow import capture_rig
from test_image_tag_removal import _image, _knowledge


@pytest.fixture
def removal(capture_rig, tmp_path, monkeypatch):
    knowledge, target, other = _knowledge(tmp_path)
    for image in capture_rig.images:
        _image(image.parent, image.name, knowledge, target, other)
    journal = OperationJournal(tmp_path / "legacy" / "operation_journal.jsonl")
    service = ImageTagRemovalService(knowledge, journal)
    def forbidden(*args, **kwargs):
        pytest.fail("Native removal touched legacy journal or whole-record rollback")
    for method in ("begin", "append_change", "finish", "prune"):
        monkeypatch.setattr(journal, method, forbidden)
    monkeypatch.setattr(service, "_restore", forbidden)
    operation = HistoryCaptureOperation(capture_rig.configuration, capture_rig.images,
        operation_kind="image_tag_removal")
    return SimpleNamespace(rig=capture_rig, service=service, target=target, other=other,
        knowledge=knowledge, operation=operation)


def apply(t, images=None, **kwargs):
    return t.service.apply(t.service.preview(images or t.rig.images, [t.target.id]),
        history_operation=t.operation, **kwargs)


def test_native_removal_preserves_evidence_and_receipts_in_exact_scope(removal):
    t = removal
    untouched = t.rig.images[2].with_suffix(".tags.json").read_bytes()
    result = apply(t, t.rig.images[:2])
    assert result.complete and result.changed == 2 and not result.operation_id
    assert result.history_operation_id == t.operation.operation_id
    assert t.target.id in t.knowledge.tags
    for item in result.items:
        context = t.operation.context_for(item.image)
        assert context.store.current_head(context.entity).version_id == item.version_id
        record = ImageRecord(item.image)
        assert record.annotation.all_structured_tags() == [t.other.display]
        assert record.annotation.source["raw_test_evidence"]["observed"] == "blue eyes"
        assert item.image.with_suffix(".txt").read_text() == "blue eyes, smile"
        assert item.image.read_bytes() == b"image bytes"
    assert t.rig.images[2].with_suffix(".tags.json").read_bytes() == untouched


def test_native_cancel_refresh_receipts_include_only_completed_images(removal):
    t = removal
    cancelled = [False]
    result = apply(t, should_cancel=lambda: cancelled[0],
        progress=lambda *a: cancelled.__setitem__(0, True))
    assert result.cancelled and not result.complete
    assert [item.status for item in result.items] == ["changed", "not_processed", "not_processed"]
    assert result.items[0].version_id and not result.items[1].version_id
    assert "blue eyes" in ImageRecord(t.rig.images[1]).annotation.all_structured_tags()


def test_interrupted_capture_preserves_saved_facts_and_holds_absent_retry(removal, monkeypatch):
    t = removal
    image = t.rig.images[1]
    context = t.operation.context_for(image)
    commit = context.store.commit
    def fail_second(intent):
        if intent.entity.entity_id == context.entity.entity_id:
            raise OSError("Synthetic history completion failure")
        return commit(intent)
    monkeypatch.setattr(context.store, "commit", fail_second)
    result = apply(t)
    assert not result.complete and result.history_interrupted
    assert [item.status for item in result.items] == ["changed", "interrupted", "not_processed"]
    assert ImageRecord(image).annotation.all_structured_tags() == [t.other.display]
    assert context.store.has_pending(context.entity)
    before = image.with_suffix(".tags.json").read_bytes()
    journal = context.store.journal.path.read_bytes()
    repeated = apply(t, [image])
    assert repeated.history_interrupted and not repeated.complete
    assert image.with_suffix(".tags.json").read_bytes() == before
    assert context.store.journal.path.read_bytes() == journal


def test_restart_can_review_and_selectively_restore_removal(removal):
    from core.history_browser import HistoryBrowser, BrowserSelection
    from core.image_knowledge_history import RestoreUnit
    from test_history_browser import choose_all
    t = removal
    image = t.rig.images[0]
    result = apply(t, [image])
    record = ImageRecord(image)
    record.annotation.plain_language = ["A later unrelated Description"]
    record.save_sidecar(force=True, knowledge=t.knowledge)
    browser = HistoryBrowser(t.rig.configuration, [image], operation_target=result.history_operation_id,
        knowledge=t.knowledge)
    assert browser.page().versions
    comparison = browser.preview([BrowserSelection(image, operation_id=result.history_operation_id,
        units=(RestoreUnit("tags"),))])
    outcomes = browser.apply(comparison, choices=choose_all(browser, comparison))
    assert outcomes[0].status == "complete", outcomes
    current = ImageRecord(image)
    assert "blue eyes" in current.annotation.all_structured_tags()
    assert current.annotation.plain_language == ["A later unrelated Description"]


def test_retired_global_tag_is_not_silently_recreated_by_image_restore(removal):
    from core.history_browser import HistoryBrowser, BrowserSelection
    from core.image_knowledge_history import RestoreUnit
    from test_history_browser import choose_all
    t = removal
    image = t.rig.images[0]
    result = apply(t, [image])
    t.knowledge.tags.pop(t.target.id)
    t.knowledge._rebuild_lookup()
    before = image.with_suffix(".tags.json").read_bytes()
    browser = HistoryBrowser(t.rig.configuration, [image], operation_target=result.history_operation_id,
        knowledge=t.knowledge)
    comparison = browser.preview([BrowserSelection(image, operation_id=result.history_operation_id,
        units=(RestoreUnit("tags"),))])
    outcomes = browser.apply(comparison, choices=choose_all(browser, comparison))
    assert outcomes[0].status != "complete"
    assert t.target.id not in t.knowledge.tags
    assert image.with_suffix(".tags.json").read_bytes() == before


def test_stale_check_happens_after_history_admission_before_load(removal, monkeypatch):
    t = removal
    image = t.rig.images[0]
    preview = t.service.preview([image], [t.target.id])
    original = t.operation.context_for
    def competing(path):
        context = original(path)
        record = ImageRecord(path)
        record.annotation.plain_language = ["Concurrent Description"]
        record.save_sidecar(force=True, knowledge=t.knowledge)
        return context
    monkeypatch.setattr(t.operation, "context_for", competing)
    result = t.service.apply(preview, history_operation=t.operation)
    assert result.stale == 1 and not result.complete
    assert "blue eyes" in ImageRecord(image).annotation.all_structured_tags()


def test_retired_configuration_holds_before_mutable_load(removal, monkeypatch):
    import core.image_tag_removal as module
    t = removal
    preview = t.service.preview(t.rig.images, [t.target.id])
    payload = t.rig.json.loads(t.rig.settings_path.read_bytes())
    next(iter(payload["history_storage"]["bindings"].values()))["enabled"] = False
    t.rig.settings_path.write_text(t.rig.json.dumps(payload), encoding="utf-8")
    monkeypatch.setattr(module, "ImageRecord", lambda *a, **k: pytest.fail("Loaded before admission"))
    result = t.service.apply(preview, history_operation=t.operation)
    assert [item.status for item in result.items] == ["held", "not_processed", "not_processed"]
    assert not result.complete


def test_native_noop_does_not_claim_previous_version_and_absence_is_stale_checked(removal):
    t = removal
    image = t.rig.images[0]
    assert apply(t, [image]).complete
    repeated = apply(t, [image])
    assert repeated.already_absent == 1 and repeated.complete and not repeated.items[0].version_id
    preview = t.service.preview([image], [t.target.id])
    record = ImageRecord(image)
    record.annotation.sdxl_tags.append(t.target.display)
    record.annotation.tag_identities[t.target.display] = t.target.id
    record.save_sidecar(force=True, knowledge=t.knowledge)
    result = t.service.apply(preview, history_operation=t.operation)
    assert result.stale == 1 and not result.complete


def test_native_completion_observes_exact_record_and_entity(removal):
    from core.history_versions import record_token
    t = removal
    result = apply(t, [t.rig.images[0]])
    item = result.items[0]; proof = item.evidence
    assert proof is not None
    context = t.operation.context_for(item.image)
    assert proof.entity == context.entity
    assert proof.child_operation_id == t.operation.operation_id
    assert proof.record_token == record_token(item.image.with_suffix(".tags.json").read_bytes())
    assert proof.observed_head_version_id == proof.committed_version_id == item.version_id
    repeat = apply(t, [item.image]).items[0]
    assert repeat.evidence.record_token == proof.record_token
    assert repeat.evidence.observed_head_version_id == item.version_id
    assert not repeat.evidence.committed_version_id and not repeat.version_id


def test_absent_member_without_previous_head_does_not_invent_version(removal):
    t = removal; image = t.rig.images[0]
    record = ImageRecord(image)
    for value in (t.target.display, "azure eyes"):
        record.remove_tag(value)
    record.save_sidecar(force=True, knowledge=t.knowledge)
    item = apply(t, [image]).items[0]
    assert item.status == "already_absent"
    assert item.evidence is not None
    assert not item.evidence.observed_head_version_id
    assert not item.evidence.committed_version_id and not item.version_id


def test_saved_removal_without_exact_history_payload_is_not_complete(removal, monkeypatch):
    t = removal; image = t.rig.images[0]
    context = t.operation.context_for(image)
    monkeypatch.setattr(context.store, "payload", lambda *a: b"different saved payload")
    result = apply(t, [image])
    assert not result.complete and result.history_interrupted
    assert result.items[0].status == "interrupted" and result.items[0].evidence is None
    # Completed image decisions are not undone merely because evidence is held.
    assert t.target.display not in ImageRecord(image).annotation.all_structured_tags()


def test_record_change_during_locked_observation_does_not_claim_evidence(removal, monkeypatch):
    import core.image_tag_removal as module
    t = removal; image = t.rig.images[0]
    original = module.read_record
    reads = []
    def changing(path):
        raw = original(path); reads.append(raw)
        return raw if len(reads) == 1 else b"different observed bytes"
    monkeypatch.setattr(module, "read_record", changing)
    result = apply(t, [image])
    assert not result.complete and result.history_interrupted
    assert result.items[0].evidence is None
    assert result.items[0].status == "interrupted"


def test_restart_evidence_verification_never_rebinds_image(removal, monkeypatch):
    from core.history_versions import HistoryStore
    t = removal; image = t.rig.images[0]
    item = apply(t, [image]).items[0]
    descriptor = t.rig.configuration.resolve(path=image)
    monkeypatch.setattr(HistoryStore, "bind", lambda *a: pytest.fail("Verification rebound identity"))
    assert t.service.verify_evidence(t.rig.configuration, descriptor, item.evidence, [t.target.id]) == image
    record = ImageRecord(image)
    record.annotation.plain_language = ["Later confirmed Description"]
    record.save_sidecar(force=True, knowledge=t.knowledge)
    before = image.with_suffix(".tags.json").read_bytes()
    from core.history_versions import HistoryError
    with pytest.raises(HistoryError, match="changed after removal"):
        t.service.verify_evidence(t.rig.configuration, descriptor, item.evidence, [t.target.id])
    assert image.with_suffix(".tags.json").read_bytes() == before


def test_absent_observation_rechecks_stable_identity_not_only_bytes(removal):
    from dataclasses import replace
    from core.history_versions import HistoryError, record_token
    t = removal; image = t.rig.images[0]
    item = apply(t, [image]).items[0]
    record = ImageRecord(image)
    record.annotation.sdxl_tags.append("azure eyes")
    record.annotation.tag_identities["azure eyes"] = t.target.id
    record.save_sidecar(force=True, knowledge=t.knowledge)
    # A decoder/current-review layer is still needed: even a freshly pinned
    # byte observation cannot authorize retirement when target facts exist.
    changed = replace(item.evidence, record_token=record_token(image.with_suffix(".tags.json").read_bytes()),
        committed_version_id="")
    with pytest.raises(HistoryError, match="Selected Tag facts remain"):
        t.service.verify_evidence(t.rig.configuration, t.rig.configuration.resolve(path=image), changed, [t.target.id])


@pytest.mark.parametrize("change", ["source", "configuration", "pending", "entity"])
def test_restart_verification_holds_changed_authority_without_image_writes(removal, monkeypatch, change):
    from dataclasses import replace
    from core.history_versions import HistoryError, HistoryStore
    from core.history_configuration import HistoryConfigurationError
    t = removal; image = t.rig.images[0]
    evidence = apply(t, [image]).items[0].evidence
    descriptor = t.rig.configuration.resolve(path=image)
    if change == "source": image.write_bytes(b"replacement source")
    elif change == "configuration":
        payload = t.rig.json.loads(t.rig.settings_path.read_bytes())
        next(iter(payload["history_storage"]["bindings"].values()))["enabled"] = False
        t.rig.settings_path.write_text(t.rig.json.dumps(payload), encoding="utf-8")
    elif change == "pending": monkeypatch.setattr(HistoryStore, "has_pending", lambda *a: True)
    else: evidence = replace(evidence, entity=replace(evidence.entity, entity_id="b" * 32))
    before = image.with_suffix(".tags.json").read_bytes()
    # Journal naming is owned by HistoryStore; obtain it without new binding.
    journal = HistoryStore(descriptor.scope()).journal.path
    retained = journal.read_bytes()
    with pytest.raises((HistoryError, HistoryConfigurationError)):
        t.service.verify_evidence(t.rig.configuration, descriptor, evidence, [t.target.id])
    assert image.with_suffix(".tags.json").read_bytes() == before
    assert journal.read_bytes() == retained


@pytest.fixture
def removal_dialog(removal, monkeypatch, qt_test_scope):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    from qt_app.image_tag_removal_dialog import ImageTagRemovalDialog
    app = QApplication.instance() or QApplication([])
    queued, opened, recovered = [], [], []
    dialog = ImageTagRemovalDialog(removal.service, removal.rig.images, [removal.target.id],
        pool=SimpleNamespace(start=queued.append), history_operation_factory=lambda paths: removal.operation,
        history_opener=lambda paths, operation: opened.append((paths, operation)),
        recovery_handler=recovered.append)
    dialog.show(); app.processEvents()
    queued.pop(0).run(); app.processEvents()
    yield SimpleNamespace(dialog=dialog, app=app, queued=queued, opened=opened, recovered=recovered, t=removal)
    dialog.reject()
    for task in queued:task.run()
    app.processEvents()


def test_dialog_partial_history_target_and_recovery_ignore_later_selection(removal_dialog, monkeypatch):
    t = removal_dialog
    from core.image_tag_removal import ImageTagRemovalApplyResult, ImageTagRemovalApplyItem
    image, pending, unused = t.t.rig.images
    result = ImageTagRemovalApplyResult(items=[ImageTagRemovalApplyItem(image, "changed", version_id="one"),
        ImageTagRemovalApplyItem(pending, "interrupted", error="Synthetic pending history"),
        ImageTagRemovalApplyItem(unused, "not_processed")], history_operation_id="exact-operation", history_interrupted=True)
    monkeypatch.setattr(t.t.service, "undo", lambda *a: pytest.fail("Blind Undo called"))
    t.dialog._apply_ready(result)
    assert t.dialog.changed_paths() == (image,)
    assert t.dialog.recovery_button.isEnabled()
    t.dialog._open_history()
    assert t.opened == [(t.t.rig.images, "exact-operation")]
    t.dialog._open_recovery()
    assert t.recovered == [pending]
    assert not t.dialog.completed


def test_dialog_preview_groups_counts_and_exposes_plain_selected_details(removal_dialog):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    t = removal_dialog
    dialog = t.dialog
    assert [label.text() for label in dialog.count_values] == ["3", "3", "0", "0"]
    assert "3 images" in dialog.heading.text()
    assert t.t.target.display in dialog.target_summary.text()
    assert "Confirm" in dialog.summary.text() and " | " not in dialog.summary.text()
    row = dialog.details.topLevelItem(1)
    QTest.mouseClick(dialog.details.viewport(), Qt.LeftButton,
        pos=dialog.details.visualItemRect(row).center())
    t.app.processEvents()
    assert str(t.t.rig.images[1]) in dialog.selected_details.toPlainText()
    assert t.t.target.display in dialog.selected_details.toPlainText()
    assert dialog.selected_details.isReadOnly() and not dialog.selected_details.acceptRichText()


def test_dialog_partial_counts_distinguish_saved_and_unfinished_images(removal_dialog):
    from core.image_tag_removal import ImageTagRemovalApplyResult, ImageTagRemovalApplyItem
    t = removal_dialog
    dialog = t.dialog
    images = t.t.rig.images
    dialog._apply_ready(ImageTagRemovalApplyResult(items=[
        ImageTagRemovalApplyItem(images[0], "changed"),
        ImageTagRemovalApplyItem(images[1], "already_absent"),
        ImageTagRemovalApplyItem(images[2], "interrupted", error="<unrecognized> " + "long reason " * 200),
    ], history_operation_id="exact-saved-attempt", history_interrupted=True))
    assert [label.text() for label in dialog.count_values] == ["3", "1", "1", "1"]
    assert dialog.count_labels[1].text() == "Updated"
    assert "still available" in dialog.heading.text()
    assert "stay saved" in dialog.summary.text()
    assert "<unrecognized>" in dialog.selected_details.toPlainText()
    assert len(dialog.selected_details.toPlainText()) > 2000
    assert dialog.selected_details.maximumHeight() == 104
    assert dialog.recovery_button.isVisible() and dialog.recovery_button.isEnabled()


def test_dialog_failure_keeps_long_plain_reason_out_of_primary_summary(removal_dialog):
    t = removal_dialog
    reason = "<native error> " + "Exact failure detail. " * 200
    t.dialog._failed(reason)
    assert t.dialog.selected_details.toPlainText() == reason
    assert len(t.dialog.summary.text()) < 150
    assert not t.dialog.counts.isVisible()
    assert t.dialog.details.topLevelItemCount() == 0
    assert not t.dialog.remove_button.isVisible()


def test_dialog_close_during_apply_drains_and_prevents_global_retirement(removal_dialog):
    t = removal_dialog
    t.dialog._apply()
    assert len(t.queued) == 1 and t.dialog._task is not None
    t.dialog.reject()
    assert t.dialog.isVisible() and t.dialog._task is not None
    t.queued.pop(0).run(); t.app.processEvents()
    assert t.dialog._task is None and not t.dialog.isVisible()
    assert t.dialog.result.cancelled and not t.dialog.completed


def test_close_after_last_save_retains_receipt_but_cannot_retire_tag(removal_dialog):
    t = removal_dialog
    result = apply(t.t, [t.t.rig.images[0]])
    t.dialog._task = SimpleNamespace(cancel=lambda:None)
    t.dialog.reject()
    t.dialog._apply_ready(result)
    assert not t.dialog.completed
    assert t.dialog.changed_paths() == (t.t.rig.images[0],)


def test_cancel_after_last_save_does_not_authorize_global_retirement(removal_dialog):
    t = removal_dialog
    result = apply(t.t, [t.t.rig.images[0]])
    t.dialog._task = SimpleNamespace(cancel=lambda:None)
    t.dialog._cancel_or_close()
    t.dialog._apply_ready(result)
    assert not t.dialog.completed and t.dialog.isVisible()
    assert t.dialog.cancel_button.isEnabled()
    assert t.dialog.changed_paths() == (t.t.rig.images[0],)


def test_native_scope_mismatch_holds_without_mutating_outside_member(removal):
    t = removal
    image = t.rig.images[1]
    operation = HistoryCaptureOperation(t.rig.configuration, t.rig.images[:1], operation_kind="image_tag_removal")
    before = image.with_suffix(".tags.json").read_bytes()
    result = t.service.apply(t.service.preview([image], [t.target.id]), history_operation=operation)
    assert result.count("held") == 1 and not result.complete
    assert image.with_suffix(".tags.json").read_bytes() == before


def test_pending_removal_restart_recovers_before_retry(removal, monkeypatch):
    from core.image_knowledge_history import ImageKnowledgeHistory
    t = removal
    image = t.rig.images[0]
    context = t.operation.context_for(image)
    with monkeypatch.context() as fault:
        fault.setattr(context.store, "commit", lambda *a:(_ for _ in ()).throw(OSError("Synthetic interruption")))
        assert apply(t, [image]).history_interrupted
    restarted = HistoryCaptureOperation(t.rig.configuration, [image], operation_kind="image_tag_removal")
    current = restarted.context_for(image)
    assert current.store.has_pending(current.entity)
    ImageKnowledgeHistory(current.store, knowledge=t.knowledge).reconcile(current.entity)
    assert not current.store.has_pending(current.entity)
    retry = t.service.apply(t.service.preview([image], [t.target.id]), history_operation=restarted)
    assert retry.complete and retry.already_absent == 1 and not retry.items[0].version_id


@pytest.mark.usefixtures("qt_test_scope")
def test_knowledge_callback_freezes_scope_defaults_to_tags_and_refreshes_exact_outcomes(monkeypatch, tmp_path):
    from qt_app.knowledge_page import KnowledgePage
    import qt_app.history_workflow as workflow
    selected, published, recovery, calls = [], [], [], []
    images = (tmp_path / "first.png", tmp_path / "second.png")
    units = SimpleNamespace(findData=lambda kind: 1 if kind == "tags" else -1,
        setCurrentIndex=selected.append)
    history = SimpleNamespace(active_panel=SimpleNamespace(units=units))
    def opened(page, paths, **kwargs):
        calls.append((paths, kwargs))
        return history
    monkeypatch.setattr(workflow, "open_history", opened)
    page = SimpleNamespace(state=SimpleNamespace(events=SimpleNamespace(
        publish=lambda name, **kwargs:published.append((name, kwargs)))),
        edit_image_data=SimpleNamespace(emit=recovery.append))
    assert KnowledgePage._open_tag_removal_history(page, images, "exact-operation") is history
    assert selected == [1] and calls[0][0] == images
    assert calls[0][1]["operation_target"] == "exact-operation"
    calls[0][1]["on_complete"](images[:1])
    calls[0][1]["recovery_handler"](images[1])
    assert published == [("image_data_changed", {"images":(str(images[0]),)})]
    assert recovery == [str(images[1])]


def test_visible_cancelled_removal_opens_real_exact_history_panel(removal, monkeypatch, qt_test_scope):
    """Real dialog controls and native writes, not a full main-window journey."""
    from threading import Event
    import time
    from PySide6.QtCore import Qt, QPoint
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QWidget, QDialogButtonBox
    from core.background_jobs import BackgroundJobManager
    from core.events import EventBus
    from qt_app.image_tag_removal_dialog import ImageTagRemovalDialog
    from qt_app.knowledge_page import KnowledgePage
    from qt_app.history_workflow import close_history_dialogs, history_dialogs_busy
    t = removal
    parent = qt_test_scope.show(QWidget())
    parent.state = SimpleNamespace(settings=t.rig.settings, history_configuration=t.rig.configuration,
        knowledge=t.knowledge, jobs=BackgroundJobManager(), events=EventBus())
    parent.settings = t.rig.settings
    parent.edit_image_data = SimpleNamespace(emit=lambda image: None)
    paused, release = Event(), Event()
    original_apply = t.service.apply
    def pause_after_save(preview, *, progress, **kwargs):
        def report(*args):
            progress(*args)
            if not paused.is_set():
                paused.set()
                if not release.wait(5): raise RuntimeError("Synthetic cancellation was not released")
        return original_apply(preview, progress=report, **kwargs)
    monkeypatch.setattr(t.service, "apply", pause_after_save)
    dialog = qt_test_scope.show(ImageTagRemovalDialog(t.service, t.rig.images, [t.target.id],
        parent=parent, history_operation_factory=lambda images: t.operation,
        history_opener=lambda images, operation: KnowledgePage._open_tag_removal_history(parent, images, operation)))
    def wait(predicate):
        deadline = time.monotonic() + 15
        while not predicate() and time.monotonic() < deadline:
            qt_test_scope.settle(2)
            time.sleep(.005)
        assert predicate()
    try:
        wait(lambda: dialog.preview is not None and dialog._task is None)
        QTest.mouseClick(dialog.remove_button, Qt.LeftButton)
        wait(paused.is_set)
        QTest.mouseClick(dialog.cancel_button, Qt.LeftButton)
        release.set()
        wait(lambda: dialog.result is not None and dialog._task is None)
        assert dialog.result.changed == 1 and not dialog.completed
        assert [label.text() for label in dialog.count_values] == ["3", "1", "0", "2"]
        assert t.target.id in t.knowledge.tags
        for index, image in enumerate(t.rig.images):
            record = ImageRecord(image)
            assert bool({t.target.display, *t.target.aliases}.intersection(record.annotation.sdxl_tags)) == (index != 0)
        QTest.mouseClick(dialog.history_button, Qt.LeftButton)
        history = parent._history_dialogs[-1]
        wait(lambda: history._task is None and bool(history.active_panel._records))
        panel = history.active_panel
        assert panel.units.currentData() == "tags"
        assert panel.browser.operation_target == t.operation.operation_id
        assert not dialog.isVisible() and history.isVisible()
        row = panel.changes.topLevelItem(0).child(0)
        rectangle = panel.changes.visualItemRect(row)
        QTest.mouseClick(panel.changes.viewport(), Qt.LeftButton,
            pos=rectangle.topLeft() + QPoint(8, rectangle.height() // 2))
        qt_test_scope.settle()
        assert panel.compare_button.isEnabled()
        QTest.mouseClick(panel.compare_button, Qt.LeftButton)
        wait(lambda: panel._task is None and panel.comparison.rowCount() > 0)
        buttons = panel.findChild(QDialogButtonBox)
        QTest.mouseClick(buttons.button(QDialogButtonBox.Close), Qt.LeftButton)
        wait(lambda: not parent._history_dialogs)
    finally:
        release.set()
        dialog.reject()
        close_history_dialogs(parent)
        wait(lambda: dialog._task is None and not history_dialogs_busy(parent))
        parent.state.jobs.shutdown()
        parent.close()


@pytest.mark.usefixtures("qt_test_scope")
def test_knowledge_shutdown_waits_for_removal_and_shared_history_workers(monkeypatch):
    from qt_app.knowledge_page import KnowledgePage
    calls = []
    history = SimpleNamespace(_task=object(), reject=lambda:calls.append("history"))
    removal = SimpleNamespace(has_active_tag_removal=lambda:True,
        request_tag_removal_shutdown=lambda:calls.append("removal") or True)
    maintenance = SimpleNamespace(has_active_background_work=lambda:False,
        request_background_shutdown=lambda:calls.append("maintenance") or False)
    page = SimpleNamespace(_tag_save_task=None, system_knowledge_maintenance=maintenance,
        category_workspace=removal, _history_dialogs=[history])
    assert KnowledgePage.has_active_background_work(page)
    assert KnowledgePage.request_background_shutdown(page)
    assert calls == ["history", "removal", "maintenance"]


@pytest.mark.usefixtures("qt_test_scope")
def test_workbench_refreshes_partial_removal_without_global_retirement(monkeypatch, tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication, QDialog
    from test_knowledge_workbench import _knowledge_page
    import qt_app.category_workspace as module
    app = QApplication.instance() or QApplication([])
    page, tag_path, _ = _knowledge_page(monkeypatch, tmp_path, tag_count=3)
    record = page.tags.find("workbench tag 0000")
    image = tmp_path / "completed.png"
    page.state.dataset.index = SimpleNamespace(evidence_snapshot_token=lambda:("synthetic", 1, 0),
        all_records=lambda:[SimpleNamespace(path=str(image), tags=[record.display],
            tag_sources={record.display:["Confirmed Image Knowledge"]}, sidecar_exists=True)])
    changed = []
    class Partial:
        completed = False
        def __init__(self, *a, **kwargs):
            assert callable(kwargs["history_operation_factory"])
            assert callable(kwargs["history_opener"])
        def exec(self):return QDialog.Rejected
        def changed_paths(self):return (image,)
    def choose(box):
        next(button for button in box.buttons() if button.text().startswith("Review Affected Images")).click()
        return 0
    monkeypatch.setattr(module, "ImageTagRemovalDialog", Partial)
    monkeypatch.setattr(module.QMessageBox, "exec", choose)
    page.state.events.subscribe("image_data_changed", lambda **payload:changed.extend(payload["images"]))
    before = tag_path.read_bytes()
    try:
        page.category_workspace._remove_membership_tags((record.display,))
        assert changed == [str(image)]
        assert tag_path.read_bytes() == before
        assert not page.category_workspace.has_active_tag_removal()
    finally:
        page.close(); app.processEvents()
