from __future__ import annotations

from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace
import time
from unittest.mock import Mock

import pytest
from PySide6.QtCore import Qt


@pytest.fixture
def app(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication

    return QApplication.instance() or QApplication([])


class _ImmediateTask:
    calls = []

    def __init__(self, manager, name, callable_, *, resource="cpu", key=""):
        from qt_app.workers import ProgressCallSignals

        self.manager = manager
        self.name = name
        self.callable = callable_
        self.resource = resource
        self.key = key
        self.signals = ProgressCallSignals()
        self.cancelled = False
        self.__class__.calls.append(self)

    def start(self):
        job = SimpleNamespace(update=lambda *_args: None, checkpoint=lambda: True)
        try:
            result = self.callable(job)
        except Exception as exc:
            self.signals.failed.emit(str(exc))
        else:
            self.signals.complete.emit(result)

    def cancel(self):
        self.cancelled = True


class _HoldingTask(_ImmediateTask):
    last = None

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.__class__.last = self

    def start(self):
        pass


class _Store:
    def __init__(self, groups=()):
        self.payload = {
            "schema_version": 2 if any(
                group.get("rules") is not None or group.get("ignored_members")
                for group in groups
            ) else 1,
            "groups": {group["id"]: deepcopy(group) for group in groups},
        }
        self.revision = "r0"
        self.calls = []
        self.fail_snapshot = ""

    def _next(self):
        self.revision = f"r{int(self.revision[1:]) + 1}"

    def _check(self, expected):
        if expected != self.revision:
            raise ValueError("Training collections changed. Reload and retry.")

    def snapshot(self):
        self.calls.append(("snapshot",))
        if self.fail_snapshot:
            raise ValueError(self.fail_snapshot)
        return deepcopy(self.payload), self.revision

    def create(self, name, description="", *, expected_revision):
        self._check(expected_revision)
        group = {
            "id": f"concept.{len(self.payload['groups']) + 1:032x}",
            "name": name,
            "description": description,
            "members": [],
            "created_at": "2026-09-14T00:00:00+00:00",
            "updated_at": "2026-09-14T00:00:00+00:00",
        }
        self.payload["groups"][group["id"]] = group
        self.calls.append(("create", name, description, expected_revision))
        self._next()
        return deepcopy(group)

    def edit(self, group_id, name, description, *, expected_revision):
        self._check(expected_revision)
        group = self.payload["groups"][group_id]
        group.update(name=name, description=description)
        self.calls.append(("edit", group_id, name, description, expected_revision))
        self._next()
        return deepcopy(group)

    def add_members(self, group_id, members, *, expected_revision):
        self._check(expected_revision)
        group = self.payload["groups"][group_id]
        known = {
            (row["library_id"], row["relative_path"]): row
            for row in group["members"]
        }
        for member in members:
            explicit = deepcopy(member)
            explicit.pop("membership_source", None)
            known[(member["library_id"], member["relative_path"])] = explicit
        group["members"] = list(known.values())
        restored = {
            (row["library_id"], row["relative_path"]) for row in members
        }
        group["ignored_members"] = [
            row for row in group.get("ignored_members", ())
            if (row["library_id"], row["relative_path"]) not in restored
        ]
        self.calls.append(("add", group_id, deepcopy(members), expected_revision))
        self._next()
        return deepcopy(group)

    def remove_members(self, group_id, members, *, expected_revision):
        self._check(expected_revision)
        selected = {
            (row["library_id"], row["relative_path"]) for row in members
        }
        group = self.payload["groups"][group_id]
        ignored = {
            (row["library_id"], row["relative_path"]): row
            for row in group.get("ignored_members", ())
        }
        for row in group["members"]:
            if (row["library_id"], row["relative_path"]) in selected:
                ignored[(row["library_id"], row["relative_path"])] = deepcopy(row)
        group["members"] = [
            row
            for row in group["members"]
            if (row["library_id"], row["relative_path"]) not in selected
        ]
        group["ignored_members"] = list(ignored.values())
        self.payload["schema_version"] = 2
        self.calls.append(("remove", group_id, deepcopy(members), expected_revision))
        self._next()
        return deepcopy(group)

    def restore_members(self, group_id, members, *, expected_revision):
        result = self.add_members(group_id, members, expected_revision=expected_revision)
        self.calls[-1] = ("restore", group_id, deepcopy(members), expected_revision)
        return result

    def disable_rules(self, group_id, *, expected_revision):
        self._check(expected_revision)
        group = self.payload["groups"][group_id]
        group.pop("rules", None)
        for row in group["members"]:
            row.pop("membership_source", None)
        self.calls.append(("disable_rules", group_id, expected_revision))
        self._next()
        return deepcopy(group)

    def apply_rule_update(self, prepared, dataset, *, expected_revision):
        self._check(expected_revision)
        group = self.payload["groups"][prepared.group_id]
        group["rules"] = deepcopy(prepared.preview.rules)
        manual = [
            deepcopy(row) for row in group["members"]
            if row.get("membership_source", "manual") == "manual"
        ]
        automatic = [
            {**deepcopy(row), "membership_source": "automatic"}
            for row in prepared.members
        ]
        group["members"] = manual + automatic
        self.payload["schema_version"] = 2
        self.calls.append(("apply_rules", prepared, expected_revision))
        self._next()
        return deepcopy(group)

    def recover(self):
        self.calls.append(("recover",))
        self.fail_snapshot = ""
        return "committed"


def _member(index=1):
    return {
        "library_id": "library.synthetic",
        "relative_path": f"folder/image-{index:04d}.png",
        "image_sha256": f"{index:064x}"[-64:],
    }


def _rules():
    return {
        "schema_version": 1,
        "library_ids": ["library.synthetic"],
        "match_mode": "all",
        "include_tags": ["blue", "ceramic"],
        "exclude_tags": ["broken"],
        "include_words": ["front view"],
        "exclude_words": ["watermark"],
    }


def _dataset():
    from core.federated_dataset import LibraryImageIdentity

    identity = LibraryImageIdentity(
        "library.synthetic", "folder/image-0002.png"
    )
    return SimpleNamespace(
        scope_library_ids=("library.synthetic",),
        profile=lambda library_id: SimpleNamespace(name="Synthetic Library"),
        identity_for_path=lambda _path: identity,
    )


def _group(index=1, members=(), *, rules=None, ignored=()):
    result = {
        "id": f"concept.{index:032x}",
        "name": f"Collection {index}",
        "description": f"Synthetic collection {index}",
        "members": [deepcopy(value) for value in members],
        "created_at": "2026-09-14T00:00:00+00:00",
        "updated_at": "2026-09-14T00:00:00+00:00",
    }
    if rules is not None:
        result["rules"] = deepcopy(rules)
    if ignored:
        result["ignored_members"] = [deepcopy(value) for value in ignored]
    return result


def _dialog(
    monkeypatch, store, *, selected=(), scope_current=None,
    dataset_current=None, dataset=None,
):
    import qt_app.concept_group_dialog as module

    _ImmediateTask.calls.clear()
    monkeypatch.setattr(module, "CoordinatedCallTask", _ImmediateTask)
    return module.ConceptGroupDialog(
        object(), store, dataset or object(), selected_paths=selected,
        scope_current=scope_current, dataset_current=dataset_current,
    )


def test_empty_state_can_create_without_adding_dataset_selection(app, monkeypatch):
    store = _Store()
    dialog = _dialog(monkeypatch, store, selected=(Path("selected.png"),))
    assert dialog.groups.count() == 0
    dialog.begin_create()
    dialog.name.setText("Blue ceramic")
    dialog.description.setPlainText("Reusable product collection")
    dialog.save_button.click()
    assert [call[0] for call in store.calls].count("create") == 1
    assert not any(call[0] == "add" for call in store.calls)
    assert dialog._current_group()["name"] == "Blue ceramic"
    assert dialog._current_group()["members"] == []
    assert "Chosen collection: “Blue ceramic” · 0 saved images" in dialog.concept_summary.text()
    assert "Add Selected Images" in dialog.members_empty.text()
    assert "1 image" in dialog.selection_context.text()
    assert not dialog.prepare_button.isEnabled()
    requested = []
    dialog.training_requested.connect(requested.append)
    dialog._prepare_training()
    assert requested == []
    assert "Add images to this collection" in dialog.status.text()


def test_workflow_starts_top_left_and_create_stays_local(app,monkeypatch,qt_test_scope):
    from PySide6.QtCore import QPoint
    store=_Store()
    dialog=_dialog(monkeypatch,store)
    qt_test_scope.show(dialog)
    assert dialog.empty_panel.isVisible()
    assert not dialog.browser.isVisible()
    assert not dialog.editor.isVisible()
    assert not dialog.prepare_button.isVisible()
    assert dialog.new_button.property("primary")
    assert dialog.new_button.mapTo(dialog,QPoint()).x()<25
    assert dialog.new_button.mapTo(dialog,QPoint()).y()<dialog.empty_panel.mapTo(dialog,QPoint()).y()
    dialog.new_button.click(); app.processEvents()
    assert dialog.name.hasFocus()
    assert not dialog.members_tabs.isVisible()
    assert not dialog.save_button.isEnabled()
    dialog.name.setText("New collection")
    assert dialog.save_button.isEnabled()
    assert dialog.save_button.mapTo(dialog,QPoint()).x()>dialog.width()/2
    dialog.cancel_details_button.click(); app.processEvents()
    assert dialog.empty_panel.isVisible()
    assert dialog.new_button.hasFocus()
    assert [call[0] for call in store.calls]==["snapshot"]


def test_selected_collection_finishes_bottom_right_without_losing_draft(
    app,monkeypatch,qt_test_scope,
):
    from PySide6.QtCore import QPoint
    store=_Store((_group(1,(_member(1),)),_group(2)))
    dialog=_dialog(monkeypatch,store)
    qt_test_scope.show(dialog)
    original=deepcopy(dialog._current_group())
    right=dialog.prepare_button.mapTo(dialog,QPoint(dialog.prepare_button.width(),0)).x()
    assert right>=dialog.width()-20
    assert dialog.prepare_button.mapTo(dialog,QPoint()).y()>dialog.members.mapTo(dialog,QPoint()).y()
    assert dialog.prepare_button.property("primary")
    assert dialog.prepare_button.isEnabled()
    assert not dialog.save_button.isVisible()
    assert not dialog.group_next.isVisible() and not dialog.member_next.isVisible()
    dialog.name.setText("Unsaved name")
    assert dialog.save_button.isVisible()
    assert not dialog.prepare_button.isEnabled()
    dialog.begin_create()  # Direct invocation must retain the disabled control's guard.
    assert not dialog._new_group and dialog.name.text()=="Unsaved name"
    dialog.cancel_details_button.click()
    assert dialog.name.text()==original["name"]
    dialog.new_button.click(); app.processEvents()
    dialog.name.setText("Different new collection")
    dialog.cancel_details_button.click(); app.processEvents()
    assert dialog._current_group()==original
    assert dialog.groups.currentItem().data(Qt.UserRole)==original["id"]
    assert dialog.prepare_button.isEnabled()
    assert not any(call[0] in {"create","rename"} for call in store.calls)


def test_failed_collection_load_is_not_an_empty_creation_state(app,monkeypatch,qt_test_scope):
    store=_Store(); store.fail_snapshot="Synthetic unreadable collection file"
    dialog=_dialog(monkeypatch,store)
    qt_test_scope.show(dialog)
    assert dialog.empty_panel.title_label.text()=="Collections Unavailable"
    assert not dialog.new_button.isEnabled()
    dialog.begin_create()
    assert not dialog._new_group
    store.fail_snapshot=""
    dialog.reload_button.click(); app.processEvents()
    assert dialog.empty_panel.title_label.text()=="No Training Collections"
    assert dialog.new_button.isEnabled()
    assert not any(call[0]=="create" for call in store.calls)


def test_create_and_add_is_separate_explicit_action_with_snapshot_reload(
    app, monkeypatch
):
    import core.concept_groups as concept_groups

    selected = (Path("one.png"), Path("two.png"))
    captured = [_member(1), _member(2)]
    monkeypatch.setattr(
        concept_groups, "capture_members", lambda paths, dataset, **kwargs: deepcopy(captured)
    )
    store = _Store()
    dialog = _dialog(monkeypatch, store, selected=selected, scope_current=lambda: True)
    dialog.begin_create()
    dialog.name.setText("Two views")
    assert dialog.create_add_button.text() == "Create and Add"
    assert "2 images" in dialog.selection_context.text()
    dialog.create_add_button.click()
    assert [call[0] for call in store.calls] == [
        "snapshot", "create", "snapshot", "add", "snapshot"
    ]
    assert dialog._current_group()["members"] == captured
    add_call = next(call for call in store.calls if call[0] == "add")
    assert add_call[3] == "r1"


def test_add_hashes_in_coordinator_then_refuses_changed_scope(app, monkeypatch):
    import core.concept_groups as concept_groups

    capture_calls = []
    monkeypatch.setattr(
        concept_groups,
        "capture_members",
        lambda paths, dataset, **kwargs: capture_calls.append(tuple(paths)) or [_member(9)],
    )
    store = _Store((_group(),))
    dialog = _dialog(
        monkeypatch, store, selected=(Path("nine.png"),), scope_current=lambda: False
    )
    dialog.add_button.click()
    assert capture_calls == [(Path("nine.png"),)]
    assert not any(call[0] == "add" for call in store.calls)
    assert "selection or library changed" in dialog.status.text()
    assert all(task.resource == "io" for task in _ImmediateTask.calls)


def test_remove_changes_membership_only_and_uses_loaded_revision(app, monkeypatch):
    members = [_member(1), _member(2)]
    store = _Store((_group(members=members),))
    dialog = _dialog(monkeypatch, store)
    dialog.members.selectRow(0)
    app.processEvents()
    assert dialog.remove_button.text() == "Remove Selected Images"
    assert dialog.member_selection_count.text() == "Selected: 1"
    dialog.remove_button.click()
    call = next(call for call in store.calls if call[0] == "remove")
    assert call[2] == [members[0]]
    assert call[3] == "r0"
    assert dialog._current_group()["members"] == [members[1]]
    assert dialog._current_group()["ignored_members"] == [members[0]]
    assert "automatic rules do not add them again" in dialog.remove_button.toolTip()


def test_unsaved_details_guard_membership_navigation_and_training(app, monkeypatch):
    first = _group(1, (_member(1),))
    second = _group(2)
    store = _Store((first, second))
    dialog = _dialog(monkeypatch, store, selected=(Path("selected.png"),))
    requested = []
    dialog.training_requested.connect(requested.append)
    dialog.name.setText("Edited but unsaved")
    assert dialog._details_dirty
    assert not dialog.groups.isEnabled()
    assert not dialog.add_button.isEnabled()
    assert not dialog.remove_button.isEnabled()
    assert not dialog.prepare_button.isEnabled()
    dialog.add_selected_images()
    dialog._prepare_training()
    assert not any(call[0] == "add" for call in store.calls)
    assert requested == []
    assert "Save Changes" in dialog.status.text()
    dialog.save_button.click()
    assert not dialog._details_dirty
    assert dialog._current_group()["name"] == "Edited but unsaved"
    assert dialog.groups.isEnabled()
    assert dialog.add_button.isEnabled()


def test_training_handoff_is_a_deep_copied_frozen_group(app, monkeypatch):
    from PySide6.QtWidgets import QDialog
    from qt_app.dataset_page import DatasetPage

    original = _group(members=tuple(_member(index) for index in range(1, 102)))
    store = _Store((original,))
    dialog = _dialog(monkeypatch, store)
    received = []
    page = SimpleNamespace(
        _shutdown_requested=False, plan_concept_training=Mock(return_value=False)
    )

    def handoff(snapshot):
        received.append(snapshot)
        dialog._prepare_training()
        DatasetPage._complete_concept_training_handoff(page, dialog, snapshot)

    dialog.training_requested.connect(handoff)
    assert dialog.prepare_button.text() == "Build Training Data…"
    dialog.show()
    app.processEvents()
    dialog._next_member_page()
    selected_group_id = dialog._group_id
    selected_member_page = dialog._member_page
    assert selected_member_page == 1
    dialog.prepare_button.click()
    app.processEvents()
    assert received == [original]
    assert dialog.isVisible()
    assert dialog.focusWidget() is dialog.prepare_button
    assert dialog._group_id == selected_group_id
    assert dialog._member_page == selected_member_page
    assert dialog.result() != QDialog.DialogCode.Accepted
    page.plan_concept_training.assert_called_once_with(original)
    received[0]["members"][0]["relative_path"] = "changed.png"
    assert dialog._current_group()["members"][0]["relative_path"] == "folder/image-0001.png"
    page.plan_concept_training.return_value = True
    dialog.prepare_button.click()
    assert dialog.result() == QDialog.DialogCode.Accepted


def test_collection_goal_cancel_restores_the_same_collection_context(app, monkeypatch, tmp_path):
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QDialog, QWidget
    from core import ExportProfileStore
    from qt_app.dataset_page import DatasetPage
    from qt_app import dataset_page as dataset_page_module
    from qt_app.training_candidate_plan_dialog import TrainingCandidateGoalDialog

    original = _group(members=tuple(_member(index) for index in range(1, 102)))
    dialog = _dialog(monkeypatch, _Store((original,)))
    dataset = SimpleNamespace(
        path_for_identity=lambda identity: tmp_path / identity.relative_path
    )
    page = QWidget()
    page._shutdown_requested = False
    page._training_candidate_task = None
    page.dataset = dataset
    page._dataset_scope_generation = 4
    page.export_profiles = ExportProfileStore(tmp_path / "profiles.json")
    page.settings = SimpleNamespace(export_content_level="explicit")
    page._training_export_profile_id = ""
    page.state = SimpleNamespace(jobs=object())
    page._start_training_candidate_plan = Mock()
    page.plan_concept_training = lambda group: DatasetPage.plan_concept_training(
        page, group
    )
    created_goals = []

    def create_goal(*args, **kwargs):
        goal = TrainingCandidateGoalDialog(*args, **kwargs)
        created_goals.append(goal)
        return goal

    monkeypatch.setattr(dataset_page_module, "TrainingCandidateGoalDialog", create_goal)
    dialog.training_requested.connect(
        lambda group: DatasetPage._complete_concept_training_handoff(
            page, dialog, group
        )
    )
    dialog.show()
    app.processEvents()
    dialog._next_member_page()
    selected_group_id = dialog._group_id
    selected_member_page = dialog._member_page
    cancel_timer = QTimer()
    cancel_timer.setSingleShot(True)
    cancel_timer.timeout.connect(lambda: created_goals[0].reject())
    try:
        cancel_timer.start(0)
        dialog.prepare_button.click()
        app.processEvents()

        assert len(created_goals) == 1
        assert dialog.isVisible()
        assert dialog.focusWidget() is dialog.prepare_button
        assert dialog._group_id == selected_group_id
        assert dialog._member_page == selected_member_page
        assert dialog._current_group()["members"] == original["members"]
        assert dialog.result() != QDialog.DialogCode.Accepted
        page._start_training_candidate_plan.assert_not_called()
    finally:
        cancel_timer.stop()
        dialog.close()
        page.close()


def test_collection_scope_and_frozen_dataset_selection_are_explicit(app, monkeypatch):
    selected = (Path("selected-one.png"), Path("selected-two.png"))
    empty = _dialog(monkeypatch, _Store((_group(1),)), selected=selected)
    assert empty.windowTitle() == "Training Collections"
    assert empty.new_button.text() == "Create Collection…"
    assert empty.concept_summary.accessibleName() == "Chosen collection training scope"
    assert "read-only review" in empty.prepare_button.toolTip()
    assert empty.selection_context.text() == (
        "Images selected in Dataset: 2 images. Add this exact selection to “Collection 1” "
        "with Add; saving membership does not change the Dataset images."
    )
    assert "0 saved images" in empty.concept_summary.text()
    assert "Add Selected Images" in empty.members_empty.text()

    one = _dialog(monkeypatch, _Store((_group(1, (_member(1),)),)))
    assert "1 saved image" in one.concept_summary.text()
    assert "opens read-only review and configuration" in one.concept_summary.text()
    assert "this saved image" in one.concept_summary.text()
    assert "does not write a package or start training" in one.concept_summary.text()
    assert "Add more representative images" in one.concept_summary.text()
    assert one.prepare_button.isEnabled()

    full = _dialog(
        monkeypatch,
        _Store((_group(1, (_member(1), _member(2), _member(3))),)),
    )
    assert "3 saved images" in full.concept_summary.text()
    assert "opens read-only review and configuration" in full.concept_summary.text()
    assert "all 3 saved images" in full.concept_summary.text()
    assert "compatible trainer" in full.concept_summary.text()
    assert "does not write a package or start training" in full.concept_summary.text()


def test_rule_draft_requires_preview_then_explicit_save(app, monkeypatch):
    import core.concept_groups as concept_groups

    prepared = []

    def prepare(group, rules, dataset, **_kwargs):
        result = SimpleNamespace(
            group_id=group["id"],
            preview=SimpleNamespace(rules=deepcopy(rules), paths=(Path("match.png"),)),
            members=(_member(2),),
        )
        prepared.append(result)
        return result

    monkeypatch.setattr(concept_groups, "prepare_rule_update", prepare)
    store = _Store((_group(1, (_member(1),)),))
    dialog = _dialog(monkeypatch, store, dataset=_dataset())
    dialog.rule_library_checks["library.synthetic"].setChecked(True)
    dialog.rule_include_tags.setText("blue, ceramic")
    dialog.rule_include_words.setText("front view")
    assert dialog._rules_dirty
    assert not dialog.groups.isEnabled()
    assert not dialog.prepare_button.isEnabled()
    assert not any(call[0] == "apply_rules" for call in store.calls)
    scrolled = []
    monkeypatch.setattr(
        dialog.rules_scroll,
        "ensureWidgetVisible",
        lambda widget, *_args: scrolled.append(widget),
    )
    dialog.preview_rules_button.click()
    assert prepared
    assert dialog.save_rules_button.isEnabled()
    assert "1 matching" in dialog.rule_status.text()
    assert "1 automatic" in dialog.rule_status.text()
    assert "1 manual retained" in dialog.rule_status.text()
    assert "2 resulting images" in dialog.rule_status.text()
    assert dialog.rule_preview.rowCount() == 1
    assert dialog.rule_preview.item(0, 2).text() == "Will be added automatically"
    assert scrolled == [dialog.rule_preview]
    assert not any(call[0] == "apply_rules" for call in store.calls)
    dialog.save_rules_button.click()
    assert [call[0] for call in store.calls].count("apply_rules") == 1
    assert dialog._current_group()["rules"]["include_tags"] == ["blue", "ceramic"]
    assert not dialog._rules_dirty
    assert dialog._rules_verified
    assert dialog.prepare_button.isEnabled()


def test_rule_preview_rows_are_paged_and_classify_manual_ignored_and_automatic(
    app, monkeypatch
):
    import core.concept_groups as concept_groups
    from core.federated_dataset import LibraryImageIdentity

    paths = tuple(Path(f"match-{index:04d}.png") for index in range(1, 206))

    def identity_for_path(path):
        index = int(Path(path).stem.rsplit("-", 1)[1])
        return LibraryImageIdentity(
            "library.synthetic", f"folder/image-{index:04d}.png"
        )

    dataset = SimpleNamespace(
        scope_library_ids=("library.synthetic",),
        profile=lambda _library_id: SimpleNamespace(name="Synthetic Library"),
        identity_for_path=identity_for_path,
    )

    def prepare(group, rules, source, **_kwargs):
        return SimpleNamespace(
            group_id=group["id"],
            preview=SimpleNamespace(rules=deepcopy(rules), paths=paths),
            members=tuple(_member(index) for index in range(3, 206)),
        )

    monkeypatch.setattr(concept_groups, "prepare_rule_update", prepare)
    group = _group(1, (_member(1),), ignored=(_member(2),))
    dialog = _dialog(monkeypatch, _Store((group,)), dataset=dataset)
    dialog.rule_library_checks["library.synthetic"].setChecked(True)
    dialog.rule_include_tags.setText("blue")
    dialog.preview_rules_button.click()
    assert dialog.rule_preview.rowCount() == 100
    assert dialog.rule_preview.item(0, 2).text() == "Already included by you"
    assert dialog.rule_preview.item(1, 2).text() == "Ignored"
    assert dialog.rule_preview.item(2, 2).text() == "Will be added automatically"
    assert "205 matching" in dialog.rule_status.text()
    assert "1 ignored" in dialog.rule_status.text()
    assert "204 resulting images" in dialog.rule_status.text()
    dialog.rule_preview_next.click()
    assert dialog.rule_preview.rowCount() == 100
    dialog.rule_preview_next.click()
    assert dialog.rule_preview.rowCount() == 5


def test_saved_rules_refresh_once_on_load_and_again_before_frozen_build(
    app, monkeypatch
):
    import core.concept_groups as concept_groups

    calls = []

    def prepare(group, rules, dataset, **_kwargs):
        calls.append((group["id"], deepcopy(rules)))
        return SimpleNamespace(
            group_id=group["id"],
            preview=SimpleNamespace(rules=deepcopy(rules), paths=(Path("match.png"),)),
            members=(_member(2),),
        )

    monkeypatch.setattr(concept_groups, "prepare_rule_update", prepare)
    store = _Store((_group(1, (_member(1),), rules=_rules()),))
    dialog = _dialog(monkeypatch, store, dataset=_dataset())
    assert len(calls) == 1
    assert [call[0] for call in store.calls].count("apply_rules") == 1
    assert dialog._rules_verified
    received = []
    dialog.training_requested.connect(received.append)
    dialog.prepare_button.click()
    assert len(calls) == 2
    assert [call[0] for call in store.calls].count("apply_rules") == 2
    assert len(received) == 1
    assert received[0]["rules"] == _rules()
    assert {row["relative_path"] for row in received[0]["members"]} == {
        "folder/image-0001.png", "folder/image-0002.png"
    }


def test_rule_preview_failure_and_cancellation_keep_existing_membership(
    app, monkeypatch
):
    import core.concept_groups as concept_groups

    store = _Store((_group(1, (_member(1),)),))
    monkeypatch.setattr(
        concept_groups,
        "prepare_rule_update",
        lambda *_args, **_kwargs: (_ for _ in ()).throw(
            ValueError("source evidence changed")
        ),
    )
    dialog = _dialog(monkeypatch, store, dataset=_dataset())
    dialog.rule_library_checks["library.synthetic"].setChecked(True)
    dialog.rule_include_tags.setText("blue")
    dialog.preview_rules_button.click()
    assert dialog._rules_failed
    assert dialog._current_group()["members"] == [_member(1)]
    assert not any(call[0] == "apply_rules" for call in store.calls)
    assert "Existing collection membership was kept" in dialog.status.text()

    monkeypatch.setattr(
        __import__("qt_app.concept_group_dialog", fromlist=["CoordinatedCallTask"]),
        "CoordinatedCallTask",
        _HoldingTask,
    )
    dialog.preview_rules_button.click()
    task = _HoldingTask.last
    assert task is not None
    task.signals.cancelled.emit()
    assert dialog._rules_failed
    assert dialog._current_group()["members"] == [_member(1)]


def test_stale_rule_publish_keeps_existing_membership_and_requires_retry(
    app, monkeypatch
):
    import core.concept_groups as concept_groups

    def prepare(group, rules, dataset, **_kwargs):
        return SimpleNamespace(
            group_id=group["id"],
            preview=SimpleNamespace(rules=deepcopy(rules), paths=(Path("match.png"),)),
            members=(_member(2),),
        )

    monkeypatch.setattr(concept_groups, "prepare_rule_update", prepare)
    store = _Store((_group(1, (_member(1),)),))
    dialog = _dialog(monkeypatch, store, dataset=_dataset())
    dialog.rule_library_checks["library.synthetic"].setChecked(True)
    dialog.rule_include_tags.setText("blue")
    dialog.preview_rules_button.click()

    def stale(*_args, **_kwargs):
        raise ValueError("Collection changed after the preview")

    store.apply_rule_update = stale
    dialog.save_rules_button.click()
    assert dialog._current_group()["members"] == [_member(1)]
    assert dialog._rules_failed
    assert not dialog.prepare_button.isEnabled()
    assert "Retry" in dialog.rule_status.text()


def test_dataset_scope_change_during_rule_refresh_blocks_publication(app, monkeypatch):
    import core.concept_groups as concept_groups
    import qt_app.concept_group_dialog as module

    current = [True]
    monkeypatch.setattr(
        concept_groups,
        "prepare_rule_update",
        lambda group, rules, dataset, **_kwargs: SimpleNamespace(
            group_id=group["id"],
            preview=SimpleNamespace(rules=deepcopy(rules), paths=()),
            members=(),
        ),
    )
    store = _Store((_group(1, (_member(1),)),))
    dialog = _dialog(
        monkeypatch,
        store,
        dataset=_dataset(),
        dataset_current=lambda: current[0],
        scope_current=lambda: False,
    )
    dialog.rule_library_checks["library.synthetic"].setChecked(True)
    dialog.rule_include_tags.setText("blue")
    monkeypatch.setattr(module, "CoordinatedCallTask", _HoldingTask)
    dialog.preview_rules_button.click()
    task = _HoldingTask.last
    result = task.callable(
        SimpleNamespace(update=lambda *_args: None, checkpoint=lambda: True)
    )
    current[0] = False
    task.signals.complete.emit(result)
    assert dialog._rules_failed
    assert not any(call[0] == "apply_rules" for call in store.calls)
    assert dialog._current_group()["members"] == [_member(1)]


def test_changed_group_between_rule_publish_and_reload_requires_retry(
    app, monkeypatch
):
    import core.concept_groups as concept_groups

    monkeypatch.setattr(
        concept_groups,
        "prepare_rule_update",
        lambda group, rules, dataset, **_kwargs: SimpleNamespace(
            group_id=group["id"],
            preview=SimpleNamespace(rules=deepcopy(rules), paths=()),
            members=(),
        ),
    )
    store = _Store((_group(1, (_member(1),)),))
    dialog = _dialog(monkeypatch, store, dataset=_dataset())
    dialog.rule_library_checks["library.synthetic"].setChecked(True)
    dialog.rule_include_tags.setText("blue")
    dialog.preview_rules_button.click()
    real_apply = store.apply_rule_update

    def apply_then_change(*args, **kwargs):
        published = real_apply(*args, **kwargs)
        store.payload["groups"][published["id"]]["description"] = "Other writer"
        store._next()
        return published

    store.apply_rule_update = apply_then_change
    dialog.save_rules_button.click()
    assert dialog._rules_failed
    assert not dialog.prepare_button.isEnabled()
    assert "saved collection" in dialog.rule_status.text()


def test_disabling_rules_keeps_current_images_as_manual_membership(app, monkeypatch):
    import core.concept_groups as concept_groups

    monkeypatch.setattr(
        concept_groups,
        "prepare_rule_update",
        lambda group, rules, dataset, **_kwargs: SimpleNamespace(
            group_id=group["id"],
            preview=SimpleNamespace(rules=deepcopy(rules), paths=()),
            members=(_member(2),),
        ),
    )
    automatic = {**_member(2), "membership_source": "automatic"}
    store = _Store((_group(1, (_member(1), automatic), rules=_rules()),))
    dialog = _dialog(monkeypatch, store, dataset=_dataset())
    assert dialog.disable_rules_button.isEnabled()
    dialog.disable_rules_button.click()
    group = dialog._current_group()
    assert "rules" not in group
    assert all("membership_source" not in row for row in group["members"])
    assert {row["relative_path"] for row in group["members"]} == {
        "folder/image-0001.png", "folder/image-0002.png"
    }
    assert [call[0] for call in store.calls].count("apply_rules") == 1


def test_ignored_images_restore_only_after_exact_worker_recapture(app, monkeypatch):
    import core.concept_groups as concept_groups
    from core.federated_dataset import LibraryImageIdentity

    ignored = _member(4)
    identity = LibraryImageIdentity(ignored["library_id"], ignored["relative_path"])
    path = Path("ignored-image.png").absolute()
    dataset = _dataset()
    dataset.path_for_identity = lambda value: path if value == identity else None
    dataset.identity_for_path = lambda value: identity if Path(value).absolute() == path else None
    monkeypatch.setattr(
        concept_groups,
        "capture_members",
        lambda paths, source, **_kwargs: [deepcopy(ignored)] if tuple(paths) == (path,) else [],
    )
    store = _Store((_group(1, (_member(1),), ignored=(ignored,)),))
    dialog = _dialog(monkeypatch, store, dataset=dataset)
    assert dialog.ignored_members.rowCount() == 1
    assert dialog.members_tabs.tabText(2) == "Ignored Images (1)"
    dialog.ignored_members.selectRow(0)
    app.processEvents()
    assert dialog.restore_button.text() == "Restore Selected Images"
    assert dialog.ignored_selection_count.text() == "Selected: 1"
    assert dialog.view_ignored_button.isEnabled()
    viewed = []
    dialog.image_requested.connect(viewed.append)
    dialog.view_ignored_button.click()
    assert viewed == [ignored]
    dialog.restore_button.click()
    assert any(call[0] == "restore" for call in store.calls)
    assert dialog._current_group().get("ignored_members", []) == []
    assert ignored in dialog._current_group()["members"]


def test_ignored_restore_rejects_replaced_bytes_without_publishing(app, monkeypatch):
    import core.concept_groups as concept_groups
    from core.federated_dataset import LibraryImageIdentity

    ignored = _member(5)
    identity = LibraryImageIdentity(ignored["library_id"], ignored["relative_path"])
    path = Path("changed-image.png").absolute()
    dataset = _dataset()
    dataset.path_for_identity = lambda _value: path
    dataset.identity_for_path = lambda _value: identity
    changed = {**ignored, "image_sha256": "f" * 64}
    monkeypatch.setattr(
        concept_groups, "capture_members", lambda *_args, **_kwargs: [changed]
    )
    store = _Store((_group(1, ignored=(ignored,)),))
    dialog = _dialog(monkeypatch, store, dataset=dataset)
    dialog.ignored_members.selectRow(0)
    app.processEvents()
    dialog.restore_button.click()
    assert not any(call[0] == "restore" for call in store.calls)
    assert dialog._current_group()["ignored_members"] == [ignored]
    assert "not restored" in dialog.status.text()


def test_groups_and_members_are_bounded_by_pages(app, monkeypatch):
    groups = [_group(index) for index in range(1, 53)]
    groups[0]["members"] = [_member(index) for index in range(1, 106)]
    groups[0]["ignored_members"] = [_member(index) for index in range(201, 306)]
    store = _Store(groups)
    dialog = _dialog(monkeypatch, store)
    # Alphabetical sorting may choose a different first row; select the large group.
    dialog._group_id = groups[0]["id"]
    dialog._render()
    assert dialog.groups.count() <= dialog.GROUP_PAGE_SIZE
    assert dialog.members.rowCount() == dialog.MEMBER_PAGE_SIZE
    assert dialog.ignored_members.rowCount() == dialog.MEMBER_PAGE_SIZE
    dialog.member_next.click()
    assert dialog.members.rowCount() == 5
    dialog.ignored_next.click()
    assert dialog.ignored_members.rowCount() == 5


def test_failed_snapshot_offers_recovery_and_reloads_after_recover(app, monkeypatch):
    store = _Store()
    store.fail_snapshot = "A collection save was interrupted."
    dialog = _dialog(monkeypatch, store)
    assert dialog.recover_button.isVisibleTo(dialog)
    assert "interrupted" in dialog.status.text()
    dialog.recover_button.click()
    assert ("recover",) in store.calls
    assert not dialog.recover_button.isVisible()
    assert dialog._pending is None


def test_dialog_keeps_actions_below_scrollable_members_at_1080p(app, monkeypatch):
    dataset = SimpleNamespace(
        profile=lambda library_id: SimpleNamespace(name="Synthetic Library"),
        scope_library_ids=("library.synthetic",),
    )
    store = _Store((_group(members=(_member(1),), ignored=(_member(2),)),))
    import qt_app.concept_group_dialog as module

    _ImmediateTask.calls.clear()
    monkeypatch.setattr(module, "CoordinatedCallTask", _ImmediateTask)
    dialog = module.ConceptGroupDialog(object(), store, dataset)
    dialog.resize(1040, 760)
    dialog.show()
    app.processEvents()
    assert dialog.width() <= 1920 and dialog.height() <= 1080
    assert dialog.minimumSizeHint().height() <= 760
    assert isinstance(dialog.members, __import__("PySide6.QtWidgets", fromlist=["QTableWidget"]).QTableWidget)
    assert dialog.prepare_button.window() is dialog
    assert dialog.members_tabs.count() == 3
    for index in range(dialog.members_tabs.count()):
        dialog.members_tabs.setCurrentIndex(index)
        app.processEvents()
        assert dialog.members_tabs.currentWidget().isVisibleTo(dialog)
    assert dialog.preview_rules_button.window() is dialog
    assert dialog.restore_button.window() is dialog
    assert dialog.members.item(0, 1).text() == "Synthetic Library"
    assert "library.synthetic" in dialog.members.item(0, 1).toolTip()
    assert dialog.members.item(0, 2).text() == "You"
    assert "SHA-256" in dialog.members.item(0, 0).toolTip()
    assert dialog.members.isColumnHidden(3)
    dialog.show_identity_details.setChecked(True)
    assert not dialog.members.isColumnHidden(3)
    assert dialog.ignored_members.item(0, 2).text() == "You"
    assert (
        dialog.ignored_members.horizontalHeader().sectionResizeMode(2)
        == __import__("PySide6.QtWidgets", fromlist=["QHeaderView"]).QHeaderView.ResizeToContents
    )
    dialog.close()


def test_close_cancels_pending_work_and_discards_late_delivery(app, monkeypatch):
    import qt_app.concept_group_dialog as module

    store = _Store((_group(),))
    dialog = _dialog(monkeypatch, store)
    loaded_revision = dialog._revision
    monkeypatch.setattr(module, "CoordinatedCallTask", _HoldingTask)
    dialog.reload()
    task = _HoldingTask.last
    assert task is not None and dialog._pending is not None
    dialog.close()
    app.processEvents()
    assert task.cancelled
    task.signals.complete.emit(({"schema_version": 1, "groups": {}}, "late"))
    assert dialog._revision == loaded_revision


def test_shutdown_keeps_store_mutation_observed_until_it_settles(app, monkeypatch):
    import qt_app.concept_group_dialog as module
    from PySide6.QtWidgets import QDialog

    dialog = _dialog(monkeypatch, _Store((_group(),)))
    monkeypatch.setattr(module, "CoordinatedCallTask", _HoldingTask)
    delivered = []
    finished = []
    dialog.background_work_finished.connect(lambda: finished.append(True))
    dialog._run("Saving collection details", lambda _job: {"saved": True}, delivered.append)
    task = _HoldingTask.last
    assert dialog.has_active_background_work()
    assert dialog.request_background_shutdown()
    assert dialog.has_active_background_work()
    assert not task.cancelled
    task.signals.complete.emit({"saved": True})
    assert not dialog.has_active_background_work()
    assert delivered == []
    assert finished
    assert dialog.result() == QDialog.DialogCode.Rejected


def test_result_callback_failure_restores_controls_and_reports_reload(app, monkeypatch):
    dialog = _dialog(monkeypatch, _Store((_group(),)))
    finished = []
    dialog.background_work_finished.connect(lambda: finished.append(True))

    def broken(_result):
        raise RuntimeError("synthetic delivery failure")

    dialog._run("Synthetic delivery", lambda _job: {"ok": True}, broken)
    assert not dialog.has_active_background_work()
    assert dialog.reload_button.isEnabled()
    assert "synthetic delivery failure" in dialog.status.text()
    assert "Reload" in dialog.status.text()
    assert finished


def test_real_coordinator_and_store_complete_nested_create_reload(app, tmp_path):
    from core.background_jobs import BackgroundJobManager
    from core.concept_groups import ConceptGroupStore
    from qt_app.concept_group_dialog import ConceptGroupDialog

    jobs = BackgroundJobManager(limits={"io": 1})
    store = ConceptGroupStore(tmp_path / "concept-groups.json")
    dialog = ConceptGroupDialog(jobs, store, SimpleNamespace())

    def settle(predicate):
        deadline = time.monotonic() + 4
        while not predicate() and time.monotonic() < deadline:
            app.processEvents()
            time.sleep(.005)
        assert predicate()

    try:
        settle(lambda: not dialog.has_active_background_work())
        dialog.begin_create()
        dialog.name.setText("Actual coordinated collection")
        dialog.description.setPlainText("Created through the durable store")
        dialog.save_button.click()
        settle(
            lambda: not dialog.has_active_background_work()
            and dialog._current_group() is not None
        )
        saved, revision = store.snapshot()
        group = next(iter(saved["groups"].values()))
        assert revision == dialog._revision
        assert group["name"] == "Actual coordinated collection"
        assert group["members"] == []
        assert group["created_at"] and group["updated_at"]
    finally:
        dialog.close()
        jobs.shutdown()


def test_real_store_rule_preview_ignore_restore_and_build_snapshot(
    app, tmp_path, monkeypatch
):
    from core.concept_groups import ConceptGroupStore, capture_members
    from test_concept_groups import rule_fixture

    image_root = tmp_path / "rule-images"
    image_root.mkdir()
    dataset, paths, _rows, rules = rule_fixture(image_root)
    dataset.scope_library_ids = ("synthetic-library",)
    store = ConceptGroupStore(tmp_path / "collections.json")
    group = store.create(
        "Real rule collection", expected_revision=store.snapshot()[1]
    )
    manual = capture_members((paths[0],), dataset)
    store.add_members(
        group["id"], manual, expected_revision=store.snapshot()[1]
    )
    dialog = _dialog(
        monkeypatch, store, dataset=dataset, dataset_current=lambda: True
    )
    dialog.rule_library_checks["synthetic-library"].setChecked(True)
    dialog.rule_include_tags.setText("blue")
    dialog.preview_rules_button.click()
    assert dialog.rule_preview.rowCount() == 2
    assert "2 automatic" in dialog.rule_status.text()
    dialog.save_rules_button.click()
    assert len(dialog._current_group()["members"]) == 3

    dialog.members.selectRow(1)
    app.processEvents()
    dialog.remove_button.click()
    assert len(dialog._current_group()["members"]) == 2
    assert len(dialog._current_group()["ignored_members"]) == 1

    dialog.ignored_members.selectRow(0)
    app.processEvents()
    dialog.restore_button.click()
    assert len(dialog._current_group()["members"]) == 3
    assert dialog._current_group()["ignored_members"] == []

    received = []
    dialog.training_requested.connect(received.append)
    dialog.prepare_button.click()
    assert len(received) == 1
    assert received[0]["rules"] == rules
    assert len(received[0]["members"]) == 3
