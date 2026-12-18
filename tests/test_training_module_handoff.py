"""Train-owned Dataset draft handoff; synthetic workspace only, never native."""
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from pathlib import Path

import pytest

from core.training_module_handoff import draft_descriptor, resolve_draft
from core.training_plan_drafts import TrainingPlanDraftStore
from core.training_workspace import TrainingWorkspaceError
from suite_core.workflow_modules.contracts import initial_draft_for
from suite_core.tests.workflow_ui_fixtures import workflow_window
from test_training_draft_transfer import candidate


@pytest.fixture
def short_root():
    """Short synthetic module root; Windows path limits still apply to backups."""
    import shutil
    import tempfile
    root = Path(tempfile.mkdtemp(prefix="cg-th-"))
    try:
        yield root
    finally:
        shutil.rmtree(root, ignore_errors=True)


def saved_workspace(tmp_path, root):
    """One synthetic saved Dataset draft inside a Train module workspace."""
    workspace = root / "Suite" / "Data" / "Manager"
    store_path = workspace / "training" / "training-plan-drafts.json"
    store_path.parent.mkdir(parents=True)
    plan, image = candidate(tmp_path)
    draft = TrainingPlanDraftStore(store_path).save_plan(plan, "Handoff draft").draft
    descriptor = {"draft_id": draft.draft_id, "fingerprint": draft.fingerprint}
    return root, workspace, store_path, plan, image, draft, descriptor


def wait_for(app, predicate, timeout=15):
    from time import monotonic, sleep
    end = monotonic() + timeout
    while not predicate() and monotonic() < end:
        app.processEvents()
        sleep(0.005)
    assert predicate()


def test_descriptor_carries_saved_identity_only():
    valid = {"draft_id": "draft." + "a" * 32, "fingerprint": "b" * 64}
    assert draft_descriptor(valid) == valid
    for bad in (
        {"relative_path": "generation/drafts/" + "a" * 32 + ".json", "sha256": "b" * 64},
        {"draft_id": "draft." + "A" * 32, "fingerprint": "b" * 64},
        {"draft_id": "draft." + "a" * 32, "fingerprint": "B" * 64},
        {"draft_id": "draft." + "a" * 32},
        {**valid, "manifest": {}},
        {**valid, "draft_id": "draft." + "a" * 31},
        None,
        "draft." + "a" * 32,
    ):
        with pytest.raises(ValueError, match="exact_saved_training_handoff_required"):
            draft_descriptor(bad)


def test_component_identity_schemas_stay_separate():
    generation = {"relative_path": "generation/drafts/" + "a" * 32 + ".json", "sha256": "b" * 64}
    training = {"draft_id": "draft." + "c" * 32, "fingerprint": "d" * 64}
    assert initial_draft_for("collectigen.generate", generation) == generation
    assert initial_draft_for("collectigen.train", training) == training
    with pytest.raises(ValueError, match="exact_saved_generation_handoff_required"):
        initial_draft_for("collectigen.generate", training)
    with pytest.raises(ValueError, match="exact_saved_training_handoff_required"):
        initial_draft_for("collectigen.train", generation)
    with pytest.raises(ValueError, match="finite_workflow_component"):
        initial_draft_for("collectigen.organizer", training)
    with pytest.raises(ValueError, match="canonical_training_workspace_required"):
        resolve_draft(Path("relative"), training)


def test_resolution_rejects_stale_and_tampered_identity(tmp_path, short_root):
    _root, workspace, _store, _plan, _image, draft, descriptor = saved_workspace(tmp_path, short_root)
    resolved = resolve_draft(workspace, descriptor)
    assert (resolved.draft_id, resolved.fingerprint) == (draft.draft_id, draft.fingerprint)
    again = resolve_draft(workspace, descriptor)
    assert again.draft_id == draft.draft_id
    tampered = {**descriptor, "fingerprint": ("0" if descriptor["fingerprint"][0] != "0" else "1") + descriptor["fingerprint"][1:]}
    with pytest.raises(TrainingWorkspaceError, match="changed or disappeared"):
        resolve_draft(workspace, tampered)
    with pytest.raises(TrainingWorkspaceError, match="changed or disappeared"):
        resolve_draft(workspace, {**descriptor, "draft_id": "draft." + "9" * 32})


def test_train_window_resolves_and_reviews_the_saved_draft(tmp_path, short_root, monkeypatch):
    from PySide6.QtWidgets import QApplication
    from qt_app.training_candidate_plan_dialog import TrainingPlanDraftPickerDialog
    root, workspace, store_path, _plan, _image, draft, descriptor = saved_workspace(tmp_path, short_root)
    before = store_path.read_bytes()
    opened = []

    def record_exec(dialog):
        opened.append(dict(draft_id=dialog.selected_draft().draft_id, transient=dialog.saved_details_only))
        dialog.reject()

    monkeypatch.setattr(TrainingPlanDraftPickerDialog, "exec", record_exec)
    app, session, window = workflow_window(root, "train", initial_draft=descriptor)
    wait_for(app, lambda: bool(opened))
    assert opened == [dict(draft_id=draft.draft_id, transient=True)]
    assert window._training_draft_review_open is False
    assert store_path.read_bytes() == before
    assert not (workspace / "training" / "preparation").exists()
    assert getattr(window, "_sdxl_preparation_controller", None) is None
    QApplication.processEvents()
    window.hide()


def test_train_review_holds_close_and_clears_after_cancel(tmp_path, short_root, monkeypatch):
    from PySide6.QtWidgets import QApplication
    from qt_app.training_candidate_plan_dialog import TrainingPlanDraftPickerDialog
    root, _workspace, store_path, _plan, _image, _draft, descriptor = saved_workspace(tmp_path, short_root)
    before = store_path.read_bytes()
    holder, seen = {}, []
    app, session, window = workflow_window(root, "train")
    holder["window"] = window
    session.initial_draft = draft_descriptor(descriptor)

    def close_during_review(dialog):
        window.request_manager_return("settings")
        seen.append(dict(open_flag=window._training_draft_review_open,
                         closed=window.close(), visible=window.isVisible(),
                         notice=window.statusBar().currentMessage(),
                         target=window._return_target,
                         returns=[kind for kind, _payload in session.wire.sent if kind == "workflow-return"]))
        dialog.reject()

    monkeypatch.setattr(TrainingPlanDraftPickerDialog, "exec", close_during_review)
    window._open_initial_training_draft()
    assert seen == [dict(open_flag=True, closed=False, visible=True,
                         notice=window._TRAINING_DRAFT_CLOSE_NOTICE,
                         target="settings", returns=[])]
    assert window._training_draft_review_open is False
    assert store_path.read_bytes() == before
    assert window.close_policy.pending is False
    QApplication.processEvents()
    window.hide()


@pytest.mark.parametrize("defect", ["tampered", "missing"])
def test_train_initial_handoff_refuses_stale_identity_without_review(tmp_path, short_root, monkeypatch, defect):
    from PySide6.QtWidgets import QApplication
    from qt_app.training_candidate_plan_dialog import TrainingPlanDraftPickerDialog
    root, _workspace, _store, _plan, _image, _draft, descriptor = saved_workspace(tmp_path, short_root)
    calls = []
    monkeypatch.setattr(TrainingPlanDraftPickerDialog, "exec", lambda dialog: calls.append(dialog))
    app, session, window = workflow_window(root, "train")
    bad = (dict(descriptor, fingerprint="0" * 64) if defect == "tampered"
           else dict(descriptor, draft_id="draft." + "9" * 32))
    session.initial_draft = draft_descriptor(bad)
    window._open_initial_training_draft()
    assert calls == []
    assert window._training_draft_review_open is False
    message = window.surface.status.text()
    assert message.startswith("The reviewed Dataset draft could not be reopened. Nothing was prepared.")
    assert "changed or disappeared" in message
    QApplication.processEvents()
    window.hide()


def manager_owner():
    """Explicit synthetic workflow owner; no native handle or launch is qualified."""
    from types import SimpleNamespace as NS
    return NS(close_held=False, pending_generate_draft=None, pending_train_draft=None,
              failure_reference=None, last_health=None, return_target=None,
              reason="Idle", session=NS(workflow_selections={}),
              poll=lambda: True, begin_close=lambda: True)


def manager_window(root, owner):
    from datetime import datetime, timezone
    from types import SimpleNamespace as NS
    from suite_core.manager.window import create_window, unconfigured
    from test_training_draft_transfer import app
    application = app()
    data_root = root / "Suite" / "Data"
    session = NS(state="ready", admitted=NS(layout=NS(data_root=data_root)))
    window = create_window(unconfigured(datetime.now(timezone.utc)),
        normal_entry_session=session,
        training_draft_settings_path=data_root / "Manager" / "generation-settings.json")
    # The production owner type is admitted only with native handles; this
    # presentation-only stand-in carries the same staged-identity attributes.
    window.workflow_workspace_owner = owner
    window.workflow_applications.owner = owner
    window.resize(1600, 1000)
    window.show()
    window.generation_state()
    application.processEvents()
    return application, window


def choose_saved_draft(draft, seen=None):
    """Answer the Manager chooser with one already saved Train-owned identity."""
    from PySide6.QtWidgets import QDialog
    def choose(dialog):
        if seen is not None:
            seen.append(dict(title=dialog.windowTitle(), label=dialog.open_button.text(),
                rows=[dialog.choice.itemData(index) for index in range(dialog.choice.count())]))
        assert dialog.choice.count() >= 1
        index = next(index for index in range(dialog.choice.count())
                     if dialog.choice.itemData(index) == draft.draft_id)
        dialog.choice.setCurrentIndex(index)
        return QDialog.Accepted
    return choose


def test_manager_action_carries_saved_identity_through_route_to_train_review(
        tmp_path, short_root, monkeypatch):
    """Manager button -> staged identity -> real offer frame -> Train saved-details review."""
    from PySide6.QtWidgets import QApplication, QFileDialog
    from qt_app.training_candidate_plan_dialog import TrainingPlanDraftPickerDialog
    from suite_core.workflow_modules.owner_route import WorkflowControlActor
    from test_workflow_owner_route import _build_route

    root, workspace, store_path, _plan, _image, draft, descriptor = saved_workspace(
        tmp_path, short_root)
    before = store_path.read_bytes()
    arbitrary = []
    monkeypatch.setattr(QFileDialog, "getOpenFileName",
        lambda *args, **kwargs: arbitrary.append(args) or ("", ""))
    chooser = []
    monkeypatch.setattr(TrainingPlanDraftPickerDialog, "exec", choose_saved_draft(draft, chooser))
    owner = manager_owner()
    application, window = manager_window(root, owner)
    try:
        button = window.review_training_draft_button
        # The shared settings group is not the current page in this synthetic
        # shell; the explicit action itself must still be enabled and fire.
        assert button.isEnabled()
        button.click()
        application.processEvents()
        assert arbitrary == []
        assert chooser == [dict(title="Send a Saved Dataset Draft to Train",
            label="Review in Train", rows=[draft.draft_id])]
        assert owner.pending_train_draft == descriptor
        assert set(owner.pending_train_draft) == {"draft_id", "fingerprint"}
        assert window.statusBar().currentMessage().startswith("Saved Dataset draft selected.")
        assert window._training_draft_review_open is False
        assert store_path.read_bytes() == before
    finally:
        window.state.jobs.shutdown(wait=True)
        window.close()
        application.processEvents()

    # The real owner-route actor this Manager owner feeds validates the staged
    # identity and emits it in the actual workflow-offer frame.
    route = _build_route("train", short_root / "route", monkeypatch)
    actor = WorkflowControlActor(route.control, route.actor.selection,
                                 initial_draft=owner.pending_train_draft)
    actor.start()
    offer = next(frame for frame in route.sent if frame["kind"] == "workflow-offer")
    wire_descriptor = offer["payload"]["initial_draft"]
    assert wire_descriptor == descriptor

    # Train re-resolves the exact identity from the frame in its own store and
    # opens the existing saved-details review, holding Close/return meanwhile.
    opened = []
    def review(dialog):
        opened.append(dict(draft=dialog.selected_draft(), saved_only=dialog.saved_details_only))
        reviewed_window = dialog.parent()
        reviewed_window.request_manager_return("settings")
        assert reviewed_window.close() is False and reviewed_window.isVisible()
        assert reviewed_window.statusBar().currentMessage() == reviewed_window._TRAINING_DRAFT_CLOSE_NOTICE
        dialog.reject()
    monkeypatch.setattr(TrainingPlanDraftPickerDialog, "exec", review)
    train_app, session, train = workflow_window(root, "train", initial_draft=wire_descriptor)
    wait_for(train_app, lambda: bool(opened))
    assert [(item["draft"].draft_id, item["draft"].fingerprint) for item in opened] == [
        (draft.draft_id, draft.fingerprint)]
    assert opened[0]["saved_only"] is True
    assert train._training_draft_review_open is False
    assert [kind for kind, _payload in session.wire.sent if kind == "workflow-return"] == []
    assert train._return_target == "settings"
    assert store_path.read_bytes() == before
    assert not (workspace / "training" / "preparation").exists()
    assert getattr(train, "_sdxl_preparation_controller", None) is None
    QApplication.processEvents()
    train.hide()


def test_manager_action_cancel_stages_nothing_and_empty_catalog_is_refused(
        tmp_path, short_root, monkeypatch):
    from PySide6.QtWidgets import QApplication, QDialog, QFileDialog
    from qt_app.training_candidate_plan_dialog import TrainingPlanDraftPickerDialog

    root, _workspace, store_path, _plan, _image, _draft, _descriptor = saved_workspace(
        tmp_path, short_root)
    monkeypatch.setattr(QFileDialog, "getOpenFileName",
        lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError("arbitrary path chosen")))
    monkeypatch.setattr(TrainingPlanDraftPickerDialog, "exec", lambda dialog: QDialog.Rejected)
    owner = manager_owner()
    application, window = manager_window(root, owner)
    try:
        window.review_training_draft_button.click()
        application.processEvents()
        assert owner.pending_train_draft is None
        assert window._training_draft_review_open is False
        assert window.statusBar().currentMessage() == ""

        # No saved Train-owned draft: the explicit action refuses without a picker.
        calls = []
        monkeypatch.setattr(TrainingPlanDraftPickerDialog, "exec", lambda dialog: calls.append(dialog))
        store_path.write_text('{"schema_version": 1, "drafts": []}', encoding="utf-8")
        window.review_training_draft_button.click()
        application.processEvents()
        assert calls == [] and owner.pending_train_draft is None
        assert window.statusBar().currentMessage().startswith("No saved Dataset draft is available.")
    finally:
        window.state.jobs.shutdown(wait=True)
        window.close()
        QApplication.processEvents()


def test_train_refuses_identity_that_went_stale_after_manager_selection(
        tmp_path, short_root, monkeypatch):
    from PySide6.QtWidgets import QApplication
    from qt_app.training_candidate_plan_dialog import TrainingPlanDraftPickerDialog

    root, _workspace, store_path, _plan, _image, draft, _descriptor = saved_workspace(
        tmp_path, short_root)
    monkeypatch.setattr(TrainingPlanDraftPickerDialog, "exec", choose_saved_draft(draft))
    owner = manager_owner()
    application, window = manager_window(root, owner)
    try:
        window.review_training_draft_button.click()
        application.processEvents()
        staged = dict(owner.pending_train_draft)
    finally:
        window.state.jobs.shutdown(wait=True)
        window.close()
        application.processEvents()
    assert staged["draft_id"] == draft.draft_id

    # The Train-owned catalog changed between selection and launch.
    store_path.write_text('{"schema_version": 1, "drafts": []}', encoding="utf-8")
    calls = []
    monkeypatch.setattr(TrainingPlanDraftPickerDialog, "exec", lambda dialog: calls.append(dialog))
    train_app, _session, train = workflow_window(root, "train", initial_draft=staged)
    wait_for(train_app, lambda: "could not be reopened" in train.surface.status.text())
    assert calls == []
    assert train._training_draft_review_open is False
    assert "changed or disappeared" in train.surface.status.text()
    assert store_path.read_text(encoding="utf-8") == '{"schema_version": 1, "drafts": []}'
    QApplication.processEvents()
    train.hide()
