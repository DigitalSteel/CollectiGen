"""Native Guided Review facts, TXT bookkeeping, restart and exact UI history."""
from contextlib import contextmanager
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from core import ImageRecord
from core.history_browser import HistoryBrowser
from core.history_workflow import HistoryCaptureOperation
from test_history_workflow import capture_rig
from test_guided_review import _service, _image


@pytest.fixture
def guided_history(capture_rig, tmp_path, monkeypatch):
    service, knowledge, characters, hero, companion = _service(tmp_path)
    rig = capture_rig
    image = _image(rig.images[0].parent, rig.images[0].name, findings=[("dragon", "Local AI")])
    operation = HistoryCaptureOperation(rig.configuration, [image], operation_kind="guided_review")
    for method in ("begin", "append_change", "finish", "prune"):
        monkeypatch.setattr(service.journal, method, lambda *a, **kw:pytest.fail("Native Guided Review used general journal"))
    monkeypatch.setattr(service, "_restore_snapshot", lambda *a, **kw:pytest.fail("Native Guided Review used raw rollback"))
    return SimpleNamespace(rig=rig, service=service, knowledge=knowledge, characters=characters,
        hero=hero, companion=companion, image=image, operation=operation)


@pytest.mark.parametrize("family", ["tag", "character", "role", "outfit", "absent", "rejected", "deferred"])
def test_each_guided_decision_captures_facts_and_txt_bookkeeping(guided_history, family):
    t = guided_history
    topic = "character" if family in {"character", "role"} else "clothing" if family == "outfit" else "species"
    entry = t.service.entry_for_image(t.image, topic)
    options = dict(history_operation=t.operation)
    if family == "tag":
        result = t.service.apply_choice(entry, t.service.search_choices(topic, "dragon").choices[0], **options)
    elif family == "character":
        result = t.service.apply_choice(entry, t.service.search_choices(topic, "Hero").choices[0], **options)
    elif family == "role":
        result = t.service.assign_character_role(entry, "original_generated", **options)
    elif family == "outfit":
        outfit = t.characters.add_outfit("Travel uniform", character_ids=[t.hero.id], sdxl_tags=["blue shirt"])
        result = t.service.apply_choice(entry, t.service.search_choices(topic, "Travel uniform").choices[0],
            outfit_owner="character:" + t.hero.id, **options)
        saved = ImageRecord(t.image).annotation
        assert saved.characters[0].character_id == t.hero.id and saved.characters[0].outfit_ids == [outfit.id]
        assert "blue shirt" in t.image.with_suffix(".txt").read_text(encoding="utf-8")
    elif family == "absent":result = t.service.confirm_absent(entry, **options)
    elif family == "rejected":result = t.service.reject_candidate(entry, entry.candidates[0], **options)
    else:result = t.service.defer(entry, **options)
    assert result.status == "complete" and result.txt_verified and not result.operation_id
    assert result.history_operation_id == t.operation.operation_id and len(result.version_ids) == 2
    context = t.operation.context_for(t.image)
    assert context.store.current_head(context.entity).version_id == result.version_ids[-1]
    for version_id in result.version_ids:
        assert context.store.version(context.entity, version_id).operation_id == result.history_operation_id
    saved = ImageRecord(t.image).annotation
    assert saved.projection_state["txt"]["status"] == "verified"
    if family == "rejected":
        assert saved.source["rejected_tags"] == ["dragon"]
        assert saved.source["guided_review"]["topics"] == {}
    else:assert saved.source["guided_review"]["topics"][topic]["decision"] == result.decision
    # A fresh browser finds both exact commits without a retained dialog/session.
    page = HistoryBrowser(t.rig.configuration, [t.image], operation_target=result.history_operation_id).page()
    assert {row.version.version_id for row in page.versions if row.version.origin == "save"} == set(result.version_ids)
    assert all(row.version.operation_id == result.history_operation_id for row in page.versions)
    assert sum(row.version.origin == "baseline" for row in page.versions) == 1


def test_restart_operation_restore_returns_predecision_facts_and_preserves_txt(guided_history):
    from core.history_browser import BrowserSelection
    from core.image_knowledge_history import RestoreUnit
    from test_history_browser import choose_all
    t = guided_history
    entry = t.service.entry_for_image(t.image, "species")
    result = t.service.apply_choice(entry, t.service.search_choices("species", "dragon").choices[0], history_operation=t.operation)
    txt = t.image.with_suffix(".txt").read_bytes()
    browser = HistoryBrowser(t.rig.configuration, [t.image], operation_target=result.history_operation_id,
        knowledge=t.knowledge, characters=t.characters)
    comparison = browser.preview([BrowserSelection(t.image, operation_id=result.history_operation_id,
        units=(RestoreUnit("record"),))])
    choices = choose_all(browser, comparison)
    outcomes = browser.apply(comparison, choices=choices)
    assert outcomes[0].status == "complete", outcomes
    restored = ImageRecord(t.image).annotation
    assert "dragon" not in restored.sdxl_tags
    assert not restored.source.get("guided_review", {}).get("topics")
    assert t.image.with_suffix(".txt").read_bytes() == txt


@pytest.mark.parametrize("failed_commit", [1, 2])
def test_native_fault_preserves_fact_receipts_and_restart_pending_gate(guided_history, monkeypatch, failed_commit):
    import core.guided_review as module
    t = guided_history
    entry = t.service.entry_for_image(t.image, "species")
    context = t.operation.context_for(t.image)
    original = context.store.commit
    calls = [0]
    def commit(intent):
        calls[0] += 1
        if calls[0] == failed_commit:raise OSError("Synthetic native commit fault")
        return original(intent)
    monkeypatch.setattr(context.store, "commit", commit)
    result = t.service.confirm_absent(entry, history_operation=t.operation)
    assert result.status == "interrupted" and not result.txt_verified
    assert len(result.version_ids) == failed_commit - 1
    assert ImageRecord(t.image).annotation.source["guided_review"]["topics"]["species"]["decision"] == "confirmed_absent"
    assert context.store.has_pending(context.entity)
    raw = t.image.with_suffix(".tags.json").read_bytes()
    journal = context.store.journal.path.read_bytes()
    restarted = HistoryCaptureOperation(t.rig.configuration, [t.image], operation_kind="guided_review")
    monkeypatch.setattr(module, "ImageRecord", lambda *a, **kw:pytest.fail("Pending Guided Review loaded mutable record"))
    repeated = t.service.defer(entry, history_operation=restarted)
    assert repeated.status == "interrupted" and repeated.version_ids == ()
    assert t.image.with_suffix(".tags.json").read_bytes() == raw
    assert context.store.journal.path.read_bytes() == journal


def test_txt_failure_keeps_saved_fact_version_without_false_atomic_rollback(guided_history, monkeypatch):
    t = guided_history
    entry = t.service.entry_for_image(t.image, "species")
    monkeypatch.setattr(ImageRecord, "export_caption", Mock(side_effect=OSError("Synthetic TXT unavailable")))
    result = t.service.defer(entry, history_operation=t.operation)
    assert result.status == "projection_failed" and len(result.version_ids) == 1
    assert "Training TXT is not verified" in result.error
    context = t.operation.context_for(t.image)
    assert not context.store.has_pending(context.entity)
    assert ImageRecord(t.image).annotation.source["guided_review"]["topics"]["species"]["decision"] == "deferred"


@pytest.mark.parametrize("hold", ["cancelled", "retired", "stale"])
def test_admission_and_stale_holds_precede_mutable_load(guided_history, monkeypatch, hold):
    import core.guided_review as module
    t = guided_history
    entry = t.service.entry_for_image(t.image, "species")
    if hold == "retired":
        payload = t.rig.json.loads(t.rig.settings_path.read_bytes())
        next(iter(payload["history_storage"]["bindings"].values()))["enabled"] = False
        t.rig.settings_path.write_text(t.rig.json.dumps(payload), encoding="utf-8")
    elif hold == "stale":
        record = ImageRecord(t.image); record.annotation.plain_language = ["Newer facts"]
        record.save_sidecar(force=True)
    before = t.image.with_suffix(".tags.json").read_bytes()
    monkeypatch.setattr(module, "ImageRecord", lambda *a, **kw:pytest.fail("Held decision loaded mutable record"))
    result = t.service.confirm_absent(entry, history_operation=t.operation, should_cancel=lambda:hold == "cancelled")
    assert result.status == {"retired":"held"}.get(hold, hold)
    assert not result.version_ids and t.image.with_suffix(".tags.json").read_bytes() == before


def test_native_outfit_owner_loads_only_under_admitted_lock(guided_history, monkeypatch):
    import core.guided_review as module
    t = guided_history
    t.characters.add_outfit("Uniform", sdxl_tags=["blue shirt"])
    entry = t.service.entry_for_image(t.image, "clothing")
    choice = t.service.search_choices("clothing", "Uniform").choices[0]
    context = t.operation.context_for(t.image)
    original_lock = type(context).locked
    active = [False]
    @contextmanager
    def locked(self, image):
        with original_lock(self, image):
            before = active[0]; active[0] = True
            try:yield
            finally:active[0] = before
    monkeypatch.setattr(type(context), "locked", locked)
    original_record = module.ImageRecord
    def load(*args, **kwargs):
        assert active[0], "Outfit validation loaded before history admission"
        return original_record(*args, **kwargs)
    monkeypatch.setattr(module, "ImageRecord", load)
    result = t.service.apply_choice(entry, choice, outfit_owner="role:generic", history_operation=t.operation)
    assert result.status == "complete"


@pytest.fixture
def guided_dialog(guided_history, monkeypatch):
    from PySide6.QtWidgets import QApplication
    import qt_app.guided_review_dialog as module
    t = guided_history
    app = QApplication.instance() or QApplication([])
    state = SimpleNamespace(knowledge=t.knowledge, dataset=SimpleNamespace(images=[t.image], index=None),
        selected_image=str(t.image), events=SimpleNamespace(publish=Mock()),
        begin_long_operation=Mock(return_value=(True,"")), update_long_operation=Mock(),
        finish_long_operation=Mock(), request_long_operation_cancel=Mock())
    monkeypatch.setattr(module, "USER_DATA_DIR", t.image.parent / "synthetic-profile")
    factory = Mock(return_value=t.operation); opener = Mock(return_value=object())
    dialog = module.GuidedTagReviewDialog(state, t.service.categories, t.characters,
        history_operation_factory=factory, history_opener=opener)
    dialog.service = t.service
    dialog.topic.setCurrentIndex(dialog.topic.findData("species"))
    dialog.entries = [t.service.entry_for_image(t.image, "species")]
    dialog._queue_built = True; dialog._show_current()
    queued = []; dialog.pool = SimpleNamespace(start=queued.append)
    yield SimpleNamespace(t=t, app=app, dialog=dialog, factory=factory, opener=opener, queued=queued, state=state)
    dialog.reject(); app.processEvents()


def test_history_remains_visible_after_completion_and_topic_change(guided_dialog):
    g = guided_dialog; dialog = g.dialog
    dialog.defer_current(); g.queued.pop().run(); g.app.processEvents()
    assert dialog.current_entry() is None and dialog.undo.isEnabled()
    assert not dialog.undo.isHidden()
    exact = dialog._history_target
    dialog.topic.setCurrentIndex(dialog.topic.findData("clothing"))
    dialog.undo_last()
    g.opener.assert_called_once_with(*exact)
    assert exact == ((g.t.image,), g.t.operation.operation_id)


def test_guided_close_cancels_and_drains_without_mutating_selection(guided_dialog):
    g = guided_dialog; dialog = g.dialog
    entry = dialog.current_entry(); finished = Mock(); dialog.background_work_finished.connect(finished)
    dialog.show(); dialog.defer_current(); dialog.move_current(1); dialog.reject()
    assert dialog.isVisible() and g.queued[0].is_cancelled()
    assert not dialog.gallery.isEnabled()
    g.queued.pop().run(); g.app.processEvents()
    assert dialog.current_entry() == entry and dialog._last_result.status == "cancelled"
    assert not dialog.isVisible() and dialog._scan_task is None
    finished.assert_called_once()


def test_projection_failure_keeps_item_and_exact_recovery_route(guided_dialog, monkeypatch):
    g = guided_dialog; dialog = g.dialog
    monkeypatch.setattr(ImageRecord, "export_caption", Mock(side_effect=OSError("Synthetic TXT hold")))
    entry = dialog.current_entry(); dialog.defer_current(); g.queued.pop().run(); g.app.processEvents()
    assert dialog.current_entry() == entry and not dialog.defer_button.isEnabled()
    assert not dialog.previous.isEnabled() and not dialog.next.isEnabled()
    assert dialog.editor.isEnabled() and "Recovery" in dialog.editor.text()
    assert dialog._history_target == ((entry.image,), g.t.operation.operation_id)
    assert not g.state.events.publish.called
    recovery = Mock(); dialog.edit_image_data.connect(recovery)
    dialog.open_editor()
    recovery.assert_called_once_with(str(entry.image))
    assert dialog.current_entry() == entry


def test_guided_launch_supplies_capture_and_retains_lifetime(monkeypatch, tmp_path):
    import qt_app.review_page as module
    page = SimpleNamespace(state=object(), characters=Mock(), categories=Mock(), tags=Mock(), refresh=Mock(),
        edit_image_data=Mock(), open_dataset_image=Mock(), force_ai_requested=Mock(),
        _open_conflict_history=Mock(), _emit_background_work_finished_if_idle=Mock())
    paths = (tmp_path / "fixed.png",)
    capture = Mock(); monkeypatch.setattr(module,"capture_operation",capture)
    dialog = Mock()
    def create(*args, **kwargs):
        kwargs["history_operation_factory"](paths)
        assert kwargs["history_opener"] is page._open_conflict_history
        return dialog
    monkeypatch.setattr(module,"GuidedTagReviewDialog",create)
    module.ReviewCenterPage.open_guided_review(page)
    capture.assert_called_once_with(page,paths,operation_kind="guided_review",reason="Reviewed per-image topic decision")
    assert page._guided_dialogs == []
    dialog.deleteLater.assert_called_once()


def test_review_shutdown_waits_for_retained_guided_worker(guided_dialog):
    from qt_app.review_page import ReviewCenterPage
    g = guided_dialog
    page = SimpleNamespace(_scan_task=None, _scan_kind="", _guided_dialogs=[g.dialog],
        background_work_finished=Mock())
    page.has_active_background_work=lambda:ReviewCenterPage.has_active_background_work(page)
    g.dialog.defer_current()
    assert ReviewCenterPage.request_background_shutdown(page)
    assert g.queued[0].is_cancelled()
    g.queued.pop().run(); g.app.processEvents()
    assert not page.has_active_background_work()
