from __future__ import annotations

from types import SimpleNamespace
import pytest

pytestmark = pytest.mark.usefixtures("qt_test_scope")

from core.category_registry import CategoryRegistry
from core.character_database import CharacterDatabase
from core.conflict_policy import (
    ALLOW_ALL,
    CONFIRMED_OWNER_SEPARATION,
    REVIEWED_EXCEPTION_TAGS,
    SUBJECT_COUNT,
    ConflictAllowPolicy,
)
from core.knowledge_relationships import (
    SCOPED_CONSTRAINT,
    KnowledgeRelationship,
    RelationshipEndpoint,
)
from core.relationship_store import RelationshipStore
from core.tag_database import TagDatabase


def _environment(tmp_path, monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    import qt_app.conflict_rule_workspace as module

    app = QApplication.instance() or QApplication([])
    defaults = tmp_path / "defaults"
    defaults.mkdir()
    (defaults / "relationships.json").write_text(
        '{"schema_version": 1, "relationships": []}\n', encoding="utf-8"
    )
    (defaults / "conflicts.json").write_text(
        '{"schema_version": 3, "rules": []}\n', encoding="utf-8"
    )
    user_path = tmp_path / "user" / "relationships.json"
    monkeypatch.setattr(module, "DEFAULTS_DIR", defaults)
    monkeypatch.setattr(module, "RELATIONSHIPS_PATH", user_path)
    knowledge = TagDatabase(tmp_path / "user" / "tags.json")
    records = {
        value: knowledge.add_known_tag(value, category="other")
        for value in ("red", "blue", "two tone")
    }
    knowledge.save()
    categories = CategoryRegistry(
        "data/defaults/categories.json", tmp_path / "user" / "categories.json"
    )
    return app, module, user_path, knowledge, categories, records


def test_conflict_workspace_saves_stable_members_scope_and_allow_when(
    tmp_path, monkeypatch,
):
    app, module, user_path, knowledge, categories, records = _environment(
        tmp_path, monkeypatch
    )
    dialog = module.ConflictRuleWorkspaceDialog(
        knowledge, categories, start_new=True,
    )
    dialog.show()
    app.processEvents()
    try:
        dialog.label_edit.setText("Contrary reviewed colors")
        dialog.scope_choice.setCurrentIndex(
            dialog.scope_choice.findData("same_object")
        )
        dialog.members.set_values((records["red"].id, records["blue"].id))
        dialog.exception_tags.set_values((records["two tone"].id,))
        dialog.exception_tag_logic.setCurrentIndex(
            dialog.exception_tag_logic.findData(ALLOW_ALL)
        )
        dialog.allow_logic.setCurrentIndex(
            dialog.allow_logic.findData(ALLOW_ALL)
        )
        dialog.owner_separation.setChecked(True)
        dialog.subject_count_enabled.setChecked(True)
        dialog.subject_minimum.setValue(2)
        dialog.subject_maximum.setValue(4)
        dialog._save()

        assert dialog.changed
        stored = tuple(RelationshipStore(user_path).relationships.values())
        assert len(stored) == 1
        relationship = stored[0]
        assert relationship.id.startswith("user.scoped_constraint.")
        assert relationship.scope == "same_object"
        assert not relationship.directed
        assert {item.id for item in relationship.endpoints} == {
            records["red"].id, records["blue"].id,
        }
        policy = ConflictAllowPolicy.from_payload(
            relationship.extras["allow_when"]
        )
        assert policy.logic == ALLOW_ALL
        assert policy.condition(REVIEWED_EXCEPTION_TAGS).tag_ids == (
            records["two tone"].id,
        )
        assert policy.condition(REVIEWED_EXCEPTION_TAGS).tag_logic == ALLOW_ALL
        assert policy.condition(CONFIRMED_OWNER_SEPARATION) is not None
        count = policy.condition(SUBJECT_COUNT)
        assert (count.minimum_subjects, count.maximum_subjects) == (2, 4)
        assert "No image was changed" in dialog.save_status.text()
    finally:
        dialog.close()
        app.processEvents()


def test_conflict_workspace_preserves_staged_values_when_save_fails(
    tmp_path, monkeypatch,
):
    app, module, user_path, knowledge, categories, records = _environment(
        tmp_path, monkeypatch
    )
    dialog = module.ConflictRuleWorkspaceDialog(
        knowledge, categories, start_new=True,
    )
    dialog.label_edit.setText("Staged conflict")
    dialog.members.set_values((records["red"].id, records["blue"].id))
    dialog.owner_separation.setChecked(True)
    warnings = []
    monkeypatch.setattr(
        module.QMessageBox, "warning",
        lambda *_args: warnings.append(_args[-1]),
    )
    monkeypatch.setattr(
        dialog.service, "save_override",
        lambda *_args, **_kwargs: (_ for _ in ()).throw(OSError("simulated failure")),
    )

    dialog._save()

    assert warnings and "simulated failure" in warnings[0]
    assert dialog.label_edit.text() == "Staged conflict"
    assert dialog.members.values() == (records["red"].id, records["blue"].id)
    assert dialog.owner_separation.isChecked()
    assert not dialog.changed
    assert not user_path.exists()
    dialog.close()
    app.processEvents()


def test_default_conflict_override_retains_prior_authority_provenance(
    tmp_path, monkeypatch,
):
    app, module, user_path, knowledge, categories, records = _environment(
        tmp_path, monkeypatch
    )
    relationship = KnowledgeRelationship(
        "default.contrary",
        SCOPED_CONSTRAINT,
        (
            RelationshipEndpoint("tag", records["red"].id, "red"),
            RelationshipEndpoint("tag", records["blue"].id, "blue"),
        ),
        directed=False,
        scope="same_character",
        label="Default conflict",
        source="reviewed_fixture",
        layer="default",
    )
    store = RelationshipStore(module.DEFAULTS_DIR / "relationships.json")
    store.replace((relationship,))
    store.save_verified()
    dialog = module.ConflictRuleWorkspaceDialog(
        knowledge, categories, focus_relationship_id=relationship.id,
    )
    dialog.label_edit.setText("Reviewed personal label")
    dialog._save()

    stored = RelationshipStore(user_path).relationships[relationship.id]
    assert stored.extras["overridden_authority"] == {
        "id": relationship.id,
        "version": relationship.version,
        "source": "reviewed_fixture",
        "layer": "default",
        "disabled": False,
    }
    dialog.close()
    app.processEvents()


def test_generic_relationship_workspace_hands_conflicts_to_automation(
    tmp_path, monkeypatch,
):
    app, conflict_module, _user_path, knowledge, categories, records = _environment(
        tmp_path, monkeypatch
    )
    import qt_app.relationship_workspace as module

    relationship = KnowledgeRelationship(
        "default.contrary",
        SCOPED_CONSTRAINT,
        (
            RelationshipEndpoint("tag", records["red"].id, "red"),
            RelationshipEndpoint("tag", records["blue"].id, "blue"),
        ),
        directed=False,
        scope="same_character",
        label="Default conflict",
        source="reviewed_fixture",
        layer="default",
    )
    store = RelationshipStore(conflict_module.DEFAULTS_DIR / "relationships.json")
    store.replace((relationship,))
    store.save_verified()
    monkeypatch.setattr(module, "DEFAULTS_DIR", conflict_module.DEFAULTS_DIR)
    monkeypatch.setattr(module, "RELATIONSHIPS_PATH", tmp_path / "user" / "relationships.json")
    dialog = module.RelationshipWorkspaceDialog(
        knowledge, categories, CharacterDatabase(tmp_path),
        initial_kind=SCOPED_CONSTRAINT,
    )
    dialog.show()
    app.processEvents()

    assert dialog.current.id == relationship.id
    assert not dialog.save_button.isVisibleTo(dialog)
    assert dialog.review_conflict_button.isVisibleTo(dialog)
    assert "Rules & Automation" in dialog.save_status.text()
    dialog.review_conflict_button.click()
    app.processEvents()
    assert dialog.review_conflict_rule_id == relationship.id
    dialog.close()
    app.processEvents()


def test_tag_details_conflict_handoff_targets_stable_automation_route():
    from unittest.mock import Mock
    from qt_app.knowledge_page import KnowledgePage

    emitted = Mock()
    fake = SimpleNamespace(
        current_tag_id="stable-tag-id",
        open_automation=SimpleNamespace(emit=emitted),
    )

    KnowledgePage._open_tag_conflict_rules(fake)

    emitted.assert_called_once_with(
        "conflicts.guided_checks",
        {"tag_id": "stable-tag-id", "origin": "tag_details"},
    )


def test_tag_details_conflict_summary_names_scope_and_allow_policy(tmp_path):
    from qt_app.knowledge_page import KnowledgePage

    knowledge = TagDatabase(tmp_path / "tags.json")
    short = knowledge.add_known_tag(
        "short hair", category="appearance_hair_length"
    )
    knowledge.add_known_tag(
        "absurdly long hair", category="appearance_hair_length"
    )
    knowledge.save()

    summary = KnowledgePage._effective_conflict_summary(
        SimpleNamespace(tags=knowledge), short.id,
    )

    assert "Contrary Hair Lengths" in summary
    assert "Same subject / character" in summary
    assert "No automatic exceptions" in summary


def test_subject_clue_edit_saves_reopens_and_cancel_preserves_rule(tmp_path, monkeypatch):
    from core.conflict_policy import ConflictSubjectPolicy
    app, module, user_path, knowledge, categories, records = _environment(tmp_path, monkeypatch)
    dialog = module.ConflictRuleWorkspaceDialog(knowledge, categories, start_new=True)
    dialog.members.set_values((records["red"].id, records["blue"].id))
    dialog.single_subject_tags.set_values(("one hero",))
    dialog.multiple_subject_tags.set_values(("crowd",))
    dialog._update_preview()
    dialog._save()
    assert dialog.changed
    saved = user_path.read_bytes()
    rule_id = dialog.current.id
    reopened = module.ConflictRuleWorkspaceDialog(knowledge, categories, focus_relationship_id=rule_id)
    assert reopened.single_subject_tags.values() == ("one hero",)
    assert reopened.multiple_subject_tags.values() == ("crowd",)
    assert reopened.single_count_tags.values() == ConflictSubjectPolicy().count_tags
    reopened.single_subject_tags.set_values(("not saved",))
    reopened.reject()
    assert user_path.read_bytes() == saved
    assert not reopened.changed
    app.processEvents()


def test_rule_palette_stages_multiple_tags_and_cancel_is_local(tmp_path, monkeypatch):
    from qt_app.rule_tag_editor import RuleTagPickerDialog
    app, module, user_path, knowledge, categories, records = _environment(tmp_path, monkeypatch)
    dialog = module.ConflictRuleWorkspaceDialog(knowledge, categories, start_new=True)
    picker = RuleTagPickerDialog(dialog.members)
    picker._add("red")
    picker._add("blue")
    assert set(picker.values()) == {records["red"].id, records["blue"].id}
    picker.selected._remove(records["red"].id)
    assert picker.values() == (records["blue"].id,)
    picker.reject()
    assert not dialog.members.values()
    assert not user_path.exists()
    dialog.exception_tags.set_values((records["red"].id,))
    dialog._update_preview()
    blocked = RuleTagPickerDialog(dialog.members)
    blocked._add("red")
    assert not blocked.values()
    assert "incompatible list" in blocked.status.text()
    from unittest.mock import Mock
    monkeypatch.setattr(blocked.selected, "_drag_values", lambda _: (records["red"].id,))
    event = Mock()
    blocked.selected.dropEvent(event)
    event.ignore.assert_called_once()
    assert not blocked.selected.values()
    blocked.reject()
    dialog.reject()
    app.processEvents()


@pytest.mark.parametrize("scope", ["same_context", "future_scope"])
def test_editor_preserves_existing_scope_without_silent_image_fallback(tmp_path, monkeypatch, scope):
    app, module, user_path, knowledge, categories, records = _environment(tmp_path, monkeypatch)
    relationship = KnowledgeRelationship(
        "scoped.fixture", SCOPED_CONSTRAINT,
        tuple(RelationshipEndpoint("tag", records[name].id, name) for name in ("red", "blue")),
        directed=False, scope=scope, label="Scoped fixture", layer="default",
    )
    store = RelationshipStore(module.DEFAULTS_DIR / "relationships.json")
    store.replace((relationship,)); store.save_verified()
    dialog = module.ConflictRuleWorkspaceDialog(knowledge, categories, focus_relationship_id=relationship.id)
    assert dialog.scope_choice.currentData() == scope
    if scope == "same_context":
        dialog._save()
        assert RelationshipStore(user_path).relationships[relationship.id].scope == scope
    else:
        assert not dialog.save_button.isEnabled()
        with pytest.raises(ValueError, match="supported matching mode"):
            dialog._candidate()
        assert not user_path.exists()
    dialog.reject(); app.processEvents()


def test_editor_missing_target_does_not_edit_another_rule(tmp_path, monkeypatch):
    app, module, _, knowledge, categories, _ = _environment(tmp_path, monkeypatch)
    with pytest.raises(ValueError, match="no longer available"):
        module.ConflictRuleWorkspaceDialog(knowledge, categories, focus_relationship_id="missing")
    app.processEvents()


def test_conflict_editor_1080p_layout_and_invalid_draft(tmp_path, monkeypatch):
    import os
    from pathlib import Path
    from PySide6.QtWidgets import QListWidget
    from qt_app.theme import apply_theme
    from qt_app.rule_tag_editor import RuleTagPickerDialog
    app, module, _, knowledge, categories, records = _environment(tmp_path, monkeypatch)
    from PySide6.QtGui import QFont, QFontDatabase, QFontMetrics
    for name in ("segoeui.ttf", "segoeuib.ttf"):
        assert QFontDatabase.addApplicationFont(str(Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts" / name)) >= 0
    app.setFont(QFont("Segoe UI", 10))
    assert QFontMetrics(app.font()).inFontUcs4(ord("A"))
    apply_theme(app, "dark")
    dialog = module.ConflictRuleWorkspaceDialog(knowledge, categories, start_new=True)
    dialog.label_edit.setText("Contrary reviewed colors")
    dialog.members.set_values((records["red"].id, records["blue"].id))
    dialog._update_preview(); dialog.show(); app.processEvents()
    assert not dialog.findChildren(QListWidget)
    assert dialog.width() <= 1000 and dialog.height() <= 900
    assert dialog.save_button.isVisibleTo(dialog)
    assert dialog.editor_scroll.horizontalScrollBar().maximum() == 0
    capture_dir = os.environ.get("RULE_EDITOR_CAPTURE_DIR")
    def capture(name, widget):
        if capture_dir:
            path = Path(capture_dir); path.mkdir(parents=True, exist_ok=True)
            assert widget.grab().save(str(path / (name + ".png")))
    capture("conflict-editor", dialog)
    dialog.subject_toggle.setChecked(True)
    dialog.exceptions_toggle.setChecked(True)
    dialog.subject_count_enabled.setChecked(True)
    dialog.subject_minimum.setValue(4)
    dialog.subject_maximum.setValue(2)
    app.processEvents()
    assert not dialog.save_button.isEnabled()
    assert "maximum" in dialog.preview.text()
    dialog.subject_maximum.setValue(5)
    dialog.editor_scroll.verticalScrollBar().setValue(dialog.editor_scroll.verticalScrollBar().maximum())
    app.processEvents()
    assert dialog.save_button.isEnabled()
    capture("conflict-exceptions", dialog)
    picker = RuleTagPickerDialog(dialog.multiple_subject_tags)
    picker.show(); app.processEvents()
    assert picker.height() <= 850
    capture("conflict-tag-picker", picker)
    picker.reject(); dialog.reject(); app.processEvents()


def test_rule_tag_list_pages_without_losing_unrendered_values(tmp_path, monkeypatch):
    from qt_app.rule_tag_editor import RuleTagEditor
    app, _, _, knowledge, categories, _ = _environment(tmp_path, monkeypatch)
    editor = RuleTagEditor(knowledge, categories, relation_label="Clue", names=True)
    values = tuple(f"subject clue {index}" for index in range(170))
    editor.set_values(values)
    assert len(editor._chips) == 80
    editor._show_more()
    assert len(editor._chips) == 160
    editor._remove(values[0])
    assert editor.values() == values[1:]
    editor.close(); app.processEvents()


def test_merge_rule_tag_editor_preserves_template_validation(tmp_path, monkeypatch):
    from qt_app.automation_page import RuleEditorDialog
    from qt_app.rule_tag_editor import RuleTagPickerDialog
    app, _, _, knowledge, categories, records = _environment(tmp_path, monkeypatch)
    import os
    from pathlib import Path
    from PySide6.QtGui import QFont, QFontDatabase
    for name in ("segoeui.ttf", "segoeuib.ttf"):
        assert QFontDatabase.addApplicationFont(str(Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts" / name)) >= 0
    app.setFont(QFont("Segoe UI", 10))
    from qt_app.theme import apply_theme
    apply_theme(app, "dark")
    dialog = RuleEditorDialog(known_tags=tuple(records), sources=("red",), target="two tone",
                             template_variables={"color": ["red", "blue"]},
                             knowledge=knowledge, categories=categories)
    dialog.show(); app.processEvents()
    assert dialog.width() <= 1000 and dialog.height() <= 900
    assert dialog.wildcard_panel.isHidden()
    assert dialog.wildcard_label.isHidden()
    dialog.template_edit_toggle.setChecked(True)
    assert not dialog.wildcard_panel.isHidden()
    dialog.template_edit_toggle.setChecked(False)
    capture_dir = os.environ.get("RULE_EDITOR_CAPTURE_DIR")
    if capture_dir:
        path = Path(capture_dir); path.mkdir(parents=True, exist_ok=True)
        assert dialog.grab().save(str(path / "merge-rule-tags.png"))
        dialog.template_edit_toggle.setChecked(True); app.processEvents()
        assert dialog.grab().save(str(path / "merge-rule-templates.png"))
        dialog.template_edit_toggle.setChecked(False)
    picker = RuleTagPickerDialog(dialog.source_tags_editor)
    picker._add_literal("unknown literal")
    assert picker.values() == ("red",)
    assert "known Tag" in picker.status.text()
    picker._add("blue")
    dialog._set_rule_source_tags(picker.values())
    assert dialog.values()[1] == ["red", "blue"]
    dialog.source_choice.setCurrentText("{color} hair")
    dialog._add_source()
    assert "{color} hair" in dialog.source_tags_editor.values()
    dialog.source_tags_editor._remove("red")
    assert dialog.values()[1] == ["blue", "{color} hair"]
    assert dialog.values()[2] == "two tone"
    picker.reject(); dialog.reject(); app.processEvents()
