from __future__ import annotations

import json
from time import perf_counter
from types import SimpleNamespace

from core.category_registry import CategoryRegistry
from core.character_database import CharacterDatabase
from core.relationship_store import RelationshipStore
from core.tag_database import TagDatabase


def _dispose_dialog(dialog, app):
    """Destroy this test-owned top-level dialog before later Qt test work."""
    from PySide6.QtCore import QCoreApplication, QEvent

    search_timer=getattr(dialog,"_search_timer",None)
    if search_timer is not None:search_timer.stop()
    dialog.close()
    dialog.deleteLater()
    QCoreApplication.sendPostedEvents(dialog, QEvent.DeferredDelete)
    app.processEvents()

def test_relationship_workspace_separates_active_rows_from_disabled_history(
    tmp_path,monkeypatch,
):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    from core.knowledge_relationships import (
        SPECIFICITY,KnowledgeRelationship,RelationshipEndpoint,
    )
    from core.paths import DEFAULTS_DIR
    import qt_app.relationship_workspace as workspace_module

    app=QApplication.instance() or QApplication([])
    defaults=tmp_path/"defaults"; defaults.mkdir()
    (defaults/"relationships.json").write_text(
        '{"schema_version": 1, "relationships": []}\n',encoding="utf-8",
    )
    (defaults/"conflicts.json").write_text(
        '{"rules": []}\n',encoding="utf-8",
    )
    user_path=tmp_path/"relationships.json"
    monkeypatch.setattr(workspace_module,"DEFAULTS_DIR",defaults)
    monkeypatch.setattr(workspace_module,"RELATIONSHIPS_PATH",user_path)
    knowledge=TagDatabase(tmp_path/"tags.json")
    alpha=knowledge.add_known_tag("alpha",category="other")
    beta=knowledge.add_known_tag("beta",category="other")
    gamma=knowledge.add_known_tag("gamma",category="other")
    knowledge.save()
    active=KnowledgeRelationship(
        "user.specificity.active",SPECIFICITY,
        (
            RelationshipEndpoint("tag",alpha.id,alpha.display),
            RelationshipEndpoint("tag",beta.id,beta.display),
        ),
        directed=True,label="Broader Tag",reviewed=True,
        source="user_review",layer="user",
    )
    disabled=KnowledgeRelationship(
        "user.specificity.disabled",SPECIFICITY,
        (
            RelationshipEndpoint("tag",alpha.id,alpha.display),
            RelationshipEndpoint("tag",gamma.id,gamma.display),
        ),
        directed=True,label="Broader Tag",reviewed=True,disabled=True,
        source="user_review",layer="user",
    )
    store=RelationshipStore(user_path); store.replace((active,disabled))
    store.save_verified()
    dialog=workspace_module.RelationshipWorkspaceDialog(
        knowledge,
        CategoryRegistry(DEFAULTS_DIR/"categories.json",tmp_path/"categories.json"),
        CharacterDatabase(tmp_path),initial_kind=SPECIFICITY,
    )
    dialog.show(); app.processEvents()
    try:
        assert dialog.lifecycle_filter.currentData()=="active"
        assert dialog.relationships.count()==1
        assert dialog.relationships.item(0).text()==(
            "alpha → beta\n"
            "Broader Tag  ·  Personal  ·  Canonical  ·  Active"
        )
        assert dialog.relationship_count.text()==(
            "Showing 1 of 2 matching relationships. "
            "1 active; 1 disabled history."
        )

        dialog.lifecycle_filter.setCurrentIndex(
            dialog.lifecycle_filter.findData("disabled")
        ); app.processEvents()
        assert dialog.relationships.count()==1
        assert dialog.current.id==disabled.id
        assert "Disabled history" in dialog.relationships.item(0).text()

        dialog.lifecycle_filter.setCurrentIndex(
            dialog.lifecycle_filter.findData("all")
        ); app.processEvents()
        assert dialog.relationships.count()==2
        assert dialog.current.id==disabled.id
        assert dialog.relationship_count.text()==(
            "Showing 2 of 2 matching relationships. "
            "1 active; 1 disabled history."
        )
        dialog.search.setText("disabled history")
        QTest.qWait(180); app.processEvents()
        assert dialog.relationships.count()==1
        assert dialog.relationships.item(0).data(Qt.UserRole)==disabled.id
    finally:
        _dispose_dialog(dialog, app)


def test_relationship_workspace_search_reuses_large_endpoint_models_and_one_selection(
    tmp_path,monkeypatch,
):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    from core.knowledge_relationships import (
        SCOPED_CONSTRAINT,KnowledgeRelationship,RelationshipEndpoint,
    )
    from core.tag_database import TagRecord
    from core.relationship_workspace import RelationshipWorkspaceService
    import qt_app.relationship_workspace as workspace_module

    app=QApplication.instance() or QApplication([])
    monkeypatch.setattr(workspace_module,"DEFAULTS_DIR",tmp_path)
    (tmp_path/"relationships.json").write_text(
        '{"schema_version": 1, "relationships": []}\n',encoding="utf-8",
    )
    (tmp_path/"conflicts.json").write_text(
        '{"rules": []}\n',encoding="utf-8",
    )
    user_path=tmp_path/"user"/"relationships.json"
    monkeypatch.setattr(workspace_module,"RELATIONSHIPS_PATH",user_path)
    knowledge=TagDatabase(tmp_path/"tags.json")
    knowledge.tags={
        f"tag_{index:05d}":TagRecord(
            id=f"tag_{index:05d}",display=f"Tag {index:05d}",category="image",
        )
        for index in range(20_000)
    }
    knowledge._rebuild_lookup()
    relationships=tuple(
        KnowledgeRelationship(
            id=relationship_id,kind=SCOPED_CONSTRAINT,
            endpoints=(
                RelationshipEndpoint("tag","tag_00000","Tag 00000"),
                RelationshipEndpoint("tag",second_id,second_label),
            ),
            directed=False,scope="same_character",label=label,reviewed=True,
            source="user_review",layer="user",
        )
        for relationship_id,label,second_id,second_label in (
            ("user.scoped.alpha","Alpha pair","tag_00001","Tag 00001"),
            ("user.scoped.k_pair","K pair","tag_00002","Tag 00002"),
        )
    )
    store=RelationshipStore(user_path)
    store.replace(relationships)
    store.save_verified()
    categories=CategoryRegistry(
        "data/defaults/categories.json",tmp_path/"categories.json",
    )
    characters=CharacterDatabase(tmp_path)
    workspace_calls=[]
    original_workspace_entries=RelationshipWorkspaceService.workspace_entries

    def counted_workspace_entries(self,*args,**kwargs):
        workspace_calls.append(True)
        return original_workspace_entries(self,*args,**kwargs)

    monkeypatch.setattr(
        RelationshipWorkspaceService,"workspace_entries",counted_workspace_entries,
    )
    dialog=workspace_module.RelationshipWorkspaceDialog(
        knowledge,categories,characters,initial_kind=SCOPED_CONSTRAINT,
    )
    dialog.show(); app.processEvents()

    assert dialog.current.id=="user.scoped.alpha"
    assert "Contrary Values: Alpha pair" in dialog.relationships.item(0).text()
    assert workspace_calls==[True]
    assert len(dialog._endpoint_choice_models)==2
    assert dialog.endpoint_rows[0].choice.model() is dialog.endpoint_rows[1].choice.model()
    assert dialog.endpoint_rows[2].choice.model() is dialog.endpoint_rows[3].choice.model()
    assert dialog.endpoint_rows[0].choice.count()==20_000
    assert dialog.endpoint_rows[2].choice.count()==20_001
    endpoint_choice=dialog.endpoint_rows[0].choice
    assert endpoint_choice.completer().model() is endpoint_choice.model()
    started=perf_counter()
    endpoint_choice.completer().setCompletionPrefix("tag_19999")
    endpoint_matches=endpoint_choice.completer().completionModel().rowCount()
    endpoint_search_elapsed=perf_counter()-started
    assert endpoint_search_elapsed<0.2
    assert endpoint_matches==1
    assert (
        endpoint_choice.completer().completionModel().index(0,0).data()
        =="Tag 19999"
    )

    selection_calls=[]
    original_selection_changed=dialog._selection_changed

    def counted_selection_changed(current,previous):
        selection_calls.append(str(current.data(workspace_module.Qt.UserRole)))
        return original_selection_changed(current,previous)

    dialog._selection_changed=counted_selection_changed
    timeout_events=[]
    dialog._search_timer.timeout.connect(lambda:timeout_events.append(True))
    started=perf_counter()
    dialog.search.setText("k")
    dialog.search.setText("k ")
    dialog.search.setText("k p")
    edit_elapsed=perf_counter()-started

    assert edit_elapsed<0.2
    assert dialog._search_timer.isActive()
    assert selection_calls==[]
    assert workspace_calls==[True]
    QTest.qWait(220); app.processEvents()
    assert timeout_events==[True]
    assert selection_calls==["user.scoped.k_pair"]
    assert dialog.current.id=="user.scoped.k_pair"
    assert workspace_calls==[True]

    dialog.search.setText("k pair")
    started=perf_counter(); dialog._reload_list(); filter_elapsed=perf_counter()-started
    assert filter_elapsed<0.2
    assert selection_calls==["user.scoped.k_pair"]
    assert workspace_calls==[True]
    dialog.search.clear()
    dialog._reload_list()
    started=perf_counter(); dialog.relationships.setCurrentRow(0)
    selection_elapsed=perf_counter()-started
    assert selection_elapsed<0.2
    assert dialog.current.id=="user.scoped.alpha"
    _dispose_dialog(dialog, app)


def test_relationship_workspace_change_publishes_broad_knowledge_refresh(monkeypatch):
    import qt_app.knowledge_page as knowledge_module

    class ChangedDialog:
        changed = True

        def __init__(self, *_args, **_kwargs):
            pass

        def exec(self):
            return 0

    published = []
    monkeypatch.setattr(
        knowledge_module,"RelationshipWorkspaceDialog",ChangedDialog,
    )
    page = SimpleNamespace(
        _flush_tag_save=lambda: None,
        _tag_save_pending=False,
        tags=SimpleNamespace(tags={}),
        categories=object(),
        characters=object(),
        current_tag_id="",
        _changed=lambda: published.append("knowledge_changed"),
    )

    knowledge_module.KnowledgePage.show_relationship_workspace(page)

    assert published == ["knowledge_changed"]


def test_relationship_workspace_tag_handoff_opens_relationships_tab(monkeypatch):
    import qt_app.knowledge_page as knowledge_module

    class ReviewDialog:
        changed = False
        review_tag_id = "policy_owner"
        review_character_links = False

        def __init__(self, *_args, **_kwargs):
            pass

        def exec(self):
            return 0

    opened = []
    monkeypatch.setattr(
        knowledge_module, "RelationshipWorkspaceDialog", ReviewDialog,
    )
    page = SimpleNamespace(
        _flush_tag_save=lambda: None,
        _tag_save_pending=False,
        tags=SimpleNamespace(tags={}),
        categories=object(),
        characters=object(),
        current_tag_id="",
        _open_tag_details=lambda stable_id, **kwargs: opened.append(
            (stable_id, kwargs)
        ),
    )

    knowledge_module.KnowledgePage.show_relationship_workspace(page)

    assert opened == [("policy_owner", {
        "initial_tab": "Relationships", "initial_relationship_task": "Meaning Links",
    })]


def test_relationship_workspace_character_record_handoff_opens_focused_editor(
    monkeypatch,
):
    import qt_app.knowledge_page as knowledge_module

    class ReviewDialog:
        changed = False
        review_tag_id = ""
        review_character_links = False
        review_character_kind = "character"
        review_character_id = "hero"

        def __init__(self, *_args, **_kwargs):
            pass

        def exec(self):
            return 0

    opened = []

    class RecordDialog:
        saved = False

        def __init__(self, _service, _tags, _categories, **kwargs):
            opened.append(kwargs)

        def exec(self):
            return 0

    monkeypatch.setattr(
        knowledge_module, "RelationshipWorkspaceDialog", ReviewDialog,
    )
    monkeypatch.setattr(
        knowledge_module, "CharacterRecordEditService",
        lambda *_args: object(),
    )
    monkeypatch.setattr(
        knowledge_module, "CharacterRecordEditorDialog", RecordDialog,
    )
    page = SimpleNamespace(
        _flush_tag_save=lambda: None,
        _tag_save_pending=False,
        tags=SimpleNamespace(tags={}),
        categories=object(),
        characters=object(),
        current_tag_id="",
    )

    knowledge_module.KnowledgePage.show_relationship_workspace(page)

    assert opened == [{
        "kind": "character",
        "record_id": "hero",
        "parent": page,
    }]


def test_relationship_workspace_uses_concise_types_and_hands_semantics_to_tag_details(
    tmp_path, monkeypatch
):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication
    import qt_app.relationship_workspace as workspace_module

    app = QApplication.instance() or QApplication([])
    user_relationships = tmp_path / "relationships.json"
    monkeypatch.setattr(workspace_module, "RELATIONSHIPS_PATH", user_relationships)
    knowledge = TagDatabase(tmp_path / "tags.json")
    for value in (
        "hair",
        "short hair",
        "medium hair",
        "long hair",
        "very long hair",
        "absurdly long hair",
    ):
        knowledge.add_known_tag(value, category="appearance_hair_length")
    categories = CategoryRegistry(
        "data/defaults/categories.json",
        tmp_path / "categories.json",
    )
    characters = CharacterDatabase(tmp_path)
    dialog = workspace_module.RelationshipWorkspaceDialog(
        knowledge,
        categories,
        characters,
    )
    dialog.show()
    app.processEvents()

    assert dialog.type_choice.itemText(0) == "Other Names"
    assert "Another written name" in dialog.type_choice.itemData(0, Qt.ToolTipRole)
    assert dialog.type_choice.findText("Broader Tag") >= 0
    assert dialog.type_choice.findText("Contrary Values") >= 0
    assert dialog.type_choice.findText("Other Appearances") >= 0
    assert dialog.type_choice.findText("Version Of") >= 0
    assert dialog.type_choice.findText("Species / Traits") >= 0
    assert dialog.relationships.count() >= 6
    assert any(
        "Canonical" in dialog.relationships.item(index).text()
        for index in range(dialog.relationships.count())
    )
    dialog.lifecycle_filter.setCurrentIndex(
        dialog.lifecycle_filter.findData("all")
    )
    app.processEvents()
    allowed_row = next(
        index
        for index in range(dialog.relationships.count())
        if dialog.relationships.item(index).data(Qt.UserRole) == "hair.allowed.color"
    )
    dialog.relationships.setCurrentRow(allowed_row)
    app.processEvents()
    assert dialog.type_choice.currentText() == "Allowed Details"
    assert dialog.pattern_edit.text() == "{color} hair"
    assert "Pattern: {color} hair" in dialog.preview.text()

    target_id = "hair.length.very_long.specializes.long"
    row = next(
        index
        for index in range(dialog.relationships.count())
        if dialog.relationships.item(index).data(Qt.UserRole) == target_id
    )
    dialog.relationships.setCurrentRow(row)
    app.processEvents()
    assert dialog.type_choice.currentText() == "Broader Tag"
    assert "Allowed Together: yes" in dialog.preview.text()
    assert "Training Output" in dialog.preview.text()
    assert not dialog.save_button.isEnabled()
    assert not dialog.type_choice.isEnabled()
    assert dialog.review_tag_button.isVisibleTo(dialog)
    assert "Tag Details" in dialog.save_status.text()
    assert not dialog.changed

    source_id=dialog.current.source_endpoint.id
    dialog.review_tag_button.click()
    app.processEvents()

    assert dialog.review_tag_id==source_id
    assert not user_relationships.exists()
    _dispose_dialog(dialog, app)


def test_modifier_composition_workspace_is_read_only_and_hands_back_to_tag_details(
    tmp_path,monkeypatch,
):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from core.knowledge_relationships import MODIFIER_VALUE
    import qt_app.relationship_workspace as workspace_module

    app=QApplication.instance() or QApplication([])
    monkeypatch.setattr(
        workspace_module,"RELATIONSHIPS_PATH",tmp_path/"relationships.json",
    )
    knowledge=TagDatabase(tmp_path/"tags.json")
    base=knowledge.add_known_tag("hoodie",category="clothing_tops")
    blue=knowledge.add_known_tag("blue",category="modifier_color")
    composed=knowledge.add_known_tag("blue hoodie",category="clothing_tops")
    composed.parent_id=base.id; composed.attributes=[blue.id]
    knowledge.save()
    categories=CategoryRegistry(
        "data/defaults/categories.json",tmp_path/"categories.json",
    )
    characters=CharacterDatabase(tmp_path)
    dialog=workspace_module.RelationshipWorkspaceDialog(
        knowledge,categories,characters,
        focus_tag_id=composed.id,initial_kind=MODIFIER_VALUE,
    )
    dialog.show(); app.processEvents()

    assert dialog.relationships.count()==1
    assert dialog.current is not None and dialog.current.kind==MODIFIER_VALUE
    assert dialog.current_entry.authority=="default"
    assert not dialog.save_button.isEnabled()
    assert not dialog.type_choice.isEnabled()
    assert not dialog.enabled_check.isEnabled()
    assert dialog.review_tag_button.isVisibleTo(dialog)
    assert "Tag Details" in dialog.save_status.text()

    dialog.review_tag_button.click(); app.processEvents()
    assert dialog.review_tag_id==composed.id
    _dispose_dialog(dialog, app)


def test_character_relationship_workspace_is_read_only_and_uses_typed_editor_handoffs(
    tmp_path,monkeypatch,
):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication
    from core.knowledge_relationships import CHARACTER_SOURCE,VERSION_OF
    import qt_app.relationship_workspace as workspace_module

    app=QApplication.instance() or QApplication([])
    monkeypatch.setattr(
        workspace_module,"RELATIONSHIPS_PATH",tmp_path/"relationships.json",
    )
    knowledge=TagDatabase(tmp_path/"tags.json")
    source_tag=knowledge.add_known_tag("Example Work",category="copyright_series")
    hero_tag=knowledge.add_known_tag("Example Hero",category="character_identity")
    outfit_tag=knowledge.add_known_tag("Example Outfit",category="character_outfit")
    knowledge.save()
    characters=CharacterDatabase(tmp_path)
    source=characters.add_series(
        "Example Work",knowledge_tag={"tag_id":source_tag.id,"status":"reviewed"},
    )
    hero=characters.add_character(
        "Example Hero",series_id=source.id,
        knowledge_tag={"tag_id":hero_tag.id,"status":"reviewed"},
    )
    characters.add_outfit(
        "Example Outfit",series_id=source.id,character_ids=[hero.id],
        knowledge_tag={"tag_id":outfit_tag.id,"status":"reviewed"},
    )
    categories=CategoryRegistry(
        "data/defaults/categories.json",tmp_path/"categories.json",
    )
    dialog=workspace_module.RelationshipWorkspaceDialog(
        knowledge,categories,characters,initial_kind=CHARACTER_SOURCE,
    )
    dialog.show(); app.processEvents()
    row=next(
        index for index in range(dialog.relationships.count())
        if (
            dialog.relationships.item(index).data(Qt.UserRole)
            and next(
                entry.relationship for entry in dialog._workspace_entries
                if entry.relationship.id==dialog.relationships.item(index).data(Qt.UserRole)
            ).kind==CHARACTER_SOURCE
            and next(
                entry.relationship for entry in dialog._workspace_entries
                if entry.relationship.id==dialog.relationships.item(index).data(Qt.UserRole)
            ).source_endpoint.id==hero.id
        )
    )
    dialog.relationships.setCurrentRow(row); app.processEvents()

    assert not dialog.save_button.isEnabled()
    assert not dialog.type_choice.isEnabled()
    assert dialog.review_tag_button.isVisibleTo(dialog)
    assert "old-reader projection" in dialog.save_status.text()
    dialog.review_tag_button.click(); app.processEvents()
    assert dialog.review_tag_id==hero_tag.id
    _dispose_dialog(dialog, app)

    handoff=workspace_module.RelationshipWorkspaceDialog(
        knowledge,categories,characters,
    )
    handoff.show(); handoff._new_relationship()
    handoff.type_choice.setCurrentIndex(handoff.type_choice.findData(VERSION_OF))
    app.processEvents()
    assert not handoff.save_button.isEnabled()
    assert handoff.review_character_links_button.isVisibleTo(handoff)
    assert "Tag Details" in handoff.save_status.text()
    handoff.review_character_links_button.click(); app.processEvents()
    assert handoff.review_character_links
    _dispose_dialog(handoff, app)


def test_other_name_workspace_is_read_only_and_hands_owner_to_tag_details(
    tmp_path,monkeypatch,
):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from core.knowledge_relationships import IDENTITY_ALIAS
    import qt_app.relationship_workspace as workspace_module

    app=QApplication.instance() or QApplication([])
    monkeypatch.setattr(
        workspace_module,"RELATIONSHIPS_PATH",tmp_path/"relationships.json",
    )
    knowledge=TagDatabase(tmp_path/"tags.json")
    record=knowledge.add_known_tag("preferred name",category="image")
    record.aliases=["other name"]; knowledge._rebuild_lookup(); knowledge.save()
    categories=CategoryRegistry(
        "data/defaults/categories.json",tmp_path/"categories.json",
    )
    dialog=workspace_module.RelationshipWorkspaceDialog(
        knowledge,categories,CharacterDatabase(tmp_path),
        focus_tag_id=record.id,initial_kind=IDENTITY_ALIAS,
    )
    dialog.show(); app.processEvents()

    assert dialog.relationships.count()==1
    assert dialog.current is not None and dialog.current.kind==IDENTITY_ALIAS
    assert dialog.current_entry.authority=="compatibility"
    assert not dialog.save_button.isEnabled()
    assert not dialog.type_choice.isEnabled()
    assert dialog.review_tag_button.isVisibleTo(dialog)
    assert "Other Name" in dialog.save_status.text()

    dialog.review_tag_button.click(); app.processEvents()
    assert dialog.review_tag_id==record.id
    _dispose_dialog(dialog, app)


def test_allowed_details_workspace_shows_canonical_projection_and_hands_back_to_tag_details(
    tmp_path,monkeypatch,
):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from core import AllowedDimensionPolicyService,FoundationKnowledge
    from core.knowledge_relationships import ALLOWED_DIMENSION
    from core.paths import DEFAULTS_DIR
    import qt_app.relationship_workspace as workspace_module

    app=QApplication.instance() or QApplication([])
    user_relationships=tmp_path/"relationships.json"
    monkeypatch.setattr(workspace_module,"RELATIONSHIPS_PATH",user_relationships)
    knowledge=TagDatabase(tmp_path/"tags.json")
    base=knowledge.add_known_tag("reviewed garment",category="clothing_tops")
    knowledge.save()
    categories=CategoryRegistry(
        DEFAULTS_DIR/"categories.json",tmp_path/"categories.json",
    )
    foundation=FoundationKnowledge(
        DEFAULTS_DIR/"modifiers.json",DEFAULTS_DIR/"concepts.json",
    )
    service=AllowedDimensionPolicyService(
        knowledge,categories,foundation,
        default_path=DEFAULTS_DIR/"relationships.json",
        user_path=user_relationships,
    )
    current=service.effective_for_tag(base.id)
    service.apply(
        {base.id:("modifier_color",)},
        expected_fingerprints={base.id:current.record_fingerprint},
        backup_root=tmp_path/"backups",
    )
    base.display="renamed reviewed garment"
    knowledge._rebuild_lookup()
    knowledge.save()
    characters=CharacterDatabase(tmp_path)
    dialog=workspace_module.RelationshipWorkspaceDialog(
        knowledge,categories,characters,
        focus_tag_id=base.id,initial_kind=ALLOWED_DIMENSION,
    )
    dialog.show(); app.processEvents()

    assert dialog.relationships.count()==1
    assert dialog.current is not None and dialog.current.kind==ALLOWED_DIMENSION
    assert dialog.current_entry.authority=="personal"
    assert dialog.current_entry.migration_state=="compatibility_projection"
    assert not dialog.save_button.isEnabled()
    assert not dialog.save_button.isVisibleTo(dialog)
    assert not dialog.type_choice.isEnabled()
    assert not dialog.enabled_check.isEnabled()
    assert dialog.review_tag_button.isVisibleTo(dialog)
    assert dialog.review_tag_button.text()=="Review Allowed Details…"
    assert dialog.policy_audit_button.text()=="Review Allowed Details Policies…"
    assert "Allowed Details" in dialog.save_status.text()

    dialog.review_tag_button.click(); app.processEvents()
    assert dialog.review_tag_id==base.id
    _dispose_dialog(dialog, app)


def test_allowed_details_policy_audit_filters_direct_owners_and_hands_off(
    tmp_path, monkeypatch,
):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication, QDialog
    from core import AllowedDimensionPolicyService, FoundationKnowledge
    from core.allowed_dimension_policy import (
        AllowedDimensionPolicyUpdate, AllowedDimensionValueScope,
        VALUE_SCOPE_ALL, VALUE_SCOPE_ONLY,
    )
    from core.paths import DEFAULTS_DIR
    import qt_app.relationship_workspace as workspace_module

    app = QApplication.instance() or QApplication([])
    user_relationships = tmp_path / "relationships.json"
    monkeypatch.setattr(workspace_module, "RELATIONSHIPS_PATH", user_relationships)
    knowledge = TagDatabase(tmp_path / "tags.json")
    broad = knowledge.add_known_tag("broad policy owner", category="other")
    narrow = knowledge.add_known_tag("narrow policy owner", category="other")
    inherited = knowledge.add_known_tag("inherited policy consumer", category="other")
    inherited.parent_id = broad.id
    no_details = knowledge.add_known_tag("no details owner", category="other")
    compatibility = knowledge.add_known_tag("legacy policy owner", category="other")
    compatibility.allowed_modifier_groups = ["modifier_pattern"]
    striped = knowledge.add_known_tag("striped", category="modifier_pattern")
    knowledge.save()
    categories = CategoryRegistry(
        DEFAULTS_DIR / "categories.json", tmp_path / "categories.json",
    )
    foundation = FoundationKnowledge(
        DEFAULTS_DIR / "modifiers.json", DEFAULTS_DIR / "concepts.json",
    )
    service = AllowedDimensionPolicyService(
        knowledge, categories, foundation,
        default_path=DEFAULTS_DIR / "relationships.json",
        user_path=user_relationships,
    )
    service.apply({
        broad.id: AllowedDimensionPolicyUpdate(
            ("modifier_pattern",),
            (AllowedDimensionValueScope("modifier_pattern", VALUE_SCOPE_ALL),),
        ),
        narrow.id: AllowedDimensionPolicyUpdate(
            ("modifier_pattern",),
            (AllowedDimensionValueScope(
                "modifier_pattern", VALUE_SCOPE_ONLY, (striped.id,),
            ),),
        ),
        no_details.id: (),
    })

    audit = workspace_module.AllowedDetailsPolicyAuditDialog(service)
    audit.show(); app.processEvents()
    assert audit.windowTitle() == "Review Allowed Details Policies"
    assert audit.scope_filter.currentData() == "needs_review"
    assert audit.model.total_count == 1
    assert "legacy policy owner" in audit.model.index(0, 0).data()

    audit.scope_filter.setCurrentIndex(audit.scope_filter.findData("all_values"))
    app.processEvents()
    assert audit.model.total_count == 1
    assert audit.model.index(0, 0).data() == broad.display
    audit.scope_filter.setCurrentIndex(audit.scope_filter.findData("narrow"))
    app.processEvents()
    assert audit.model.total_count == 1
    assert audit.model.index(0, 0).data() == narrow.display
    assert inherited.id not in {entry.tag_id for entry in audit.entries}
    assert narrow.id in audit.policy_details.text()

    audit.review_button.click(); app.processEvents()
    assert audit.review_tag_id == narrow.id
    _dispose_dialog(audit, app)

    monkeypatch.setattr(
        workspace_module.AllowedDetailsPolicyAuditDialog,
        "exec",
        lambda self: setattr(self, "review_tag_id", broad.id) or QDialog.Accepted,
    )
    workspace = workspace_module.RelationshipWorkspaceDialog(
        knowledge, categories, CharacterDatabase(tmp_path),
    )
    workspace.show(); app.processEvents()
    workspace.policy_audit_button.click(); app.processEvents()
    assert workspace.review_tag_id == broad.id
    assert workspace.result() == QDialog.Accepted
    _dispose_dialog(workspace, app)


def test_relationship_migration_review_is_report_only(tmp_path, monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication, QDialog
    import qt_app.relationship_workspace as workspace_module

    app = QApplication.instance() or QApplication([])
    user_relationships = tmp_path / "relationships.json"
    monkeypatch.setattr(workspace_module, "RELATIONSHIPS_PATH", user_relationships)
    knowledge = TagDatabase(tmp_path / "tags.json")
    dirty=knowledge.add_known_tag("dirty",category="dirty")
    striped=knowledge.add_known_tag("striped",category="striped")
    alias_match=knowledge.add_known_tag("ordinary finish",category="effects")
    alias_match.aliases=["wet"]
    categories = CategoryRegistry(
        "data/defaults/categories.json",
        tmp_path / "categories.json",
    )
    characters = CharacterDatabase(tmp_path)
    shown = {}
    monkeypatch.setattr(
        workspace_module.RelationshipMigrationReportDialog,
        "exec",
        lambda self:shown.update(dialog=self) or QDialog.Rejected,
    )
    dialog = workspace_module.RelationshipWorkspaceDialog(
        knowledge,
        categories,
        characters,
    )

    dialog._review_migration()

    report=shown["dialog"]
    assert report.windowTitle()=="Relationship Migration Review"
    assert "3 of 100 match 3 stable Tag records" in report.modifier_summary.text()
    assert "Reviewed decisions: 0" in report.modifier_summary.text()
    assert "Category-backed without an explicit decision: 1" in report.modifier_summary.text()
    assert "Tags requiring review: 2" in report.modifier_summary.text()
    assert "97 remain unmatched" in report.modifier_summary.text()
    assert report.model.total_count==3
    assert "3 total exact-match candidates" in report.result_count.text()
    rows={
        report.model.index(row,1).data(Qt.DisplayRole):row
        for row in range(report.model.rowCount())
    }
    assert set(rows)=={dirty.id,striped.id,alias_match.id}
    assert "no stable family decision" in report.model.index(rows[dirty.id],4).data().casefold()
    assert "Category-backed" in report.model.index(rows[striped.id],4).data()
    assert "Canonical name: dirty" in report.model.index(rows[dirty.id],3).data()
    assert "Source fingerprint" in report.model.index(rows[dirty.id],0).data(Qt.ToolTipRole)

    report.status_filter.setCurrentIndex(report.status_filter.findData("review"))
    app.processEvents()
    assert report.model.total_count==2
    report.status_filter.setCurrentIndex(report.status_filter.findData("all"))
    report.search.setText("wet")
    app.processEvents()
    assert report.model.total_count==1
    assert report.model.index(0,1).data()==alias_match.id
    report.search.clear()
    report.group_filter.setCurrentIndex(report.group_filter.findData("pattern"))
    app.processEvents()
    assert report.model.total_count==1
    assert report.model.index(0,1).data()==striped.id
    assert not user_relationships.exists()
    assert not categories.user_path.exists()
    report.close()
    _dispose_dialog(dialog, app)


def test_relationship_migration_report_opens_needs_migration_queue(
    tmp_path, monkeypatch,
):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication, QDialog
    import qt_app.relationship_workspace as workspace_module

    app = QApplication.instance() or QApplication([])
    monkeypatch.setattr(workspace_module, "DEFAULTS_DIR", tmp_path)
    (tmp_path / "relationships.json").write_text(
        '{"schema_version": 1, "relationships": []}\n', encoding="utf-8"
    )
    (tmp_path / "conflicts.json").write_text('{"rules": []}\n', encoding="utf-8")
    (tmp_path / "modifiers.json").write_text(
        '{"schema_version": 1, "group_priorities": {}, "groups": {}}\n',
        encoding="utf-8",
    )
    (tmp_path / "concepts.json").write_text(
        '{"schema_version": 1, "concepts": []}\n', encoding="utf-8"
    )
    monkeypatch.setattr(
        workspace_module,
        "RELATIONSHIPS_PATH",
        tmp_path / "user" / "relationships.json",
    )
    knowledge = TagDatabase(tmp_path / "tags.json")
    dull = knowledge.add_known_tag("dull", category="style")
    iridescent = knowledge.add_known_tag("iridescent", category="style")
    iridescent.conflicts = [dull.id]
    knowledge._rebuild_lookup()
    categories = CategoryRegistry(
        "data/defaults/categories.json", tmp_path / "categories.json"
    )
    characters = CharacterDatabase(tmp_path)

    def request_relationship_review(self):
        assert any(
            item.kind == "scoped_constraint"
            for item in self.assessment.additions
        )
        assert self.relationship_review_count == 1
        self.review_relationships_requested = True
        return QDialog.Accepted

    monkeypatch.setattr(
        workspace_module.RelationshipMigrationReportDialog,
        "exec",
        request_relationship_review,
    )
    dialog = workspace_module.RelationshipWorkspaceDialog(
        knowledge, categories, characters,
    )

    dialog._review_migration()
    app.processEvents()

    assert dialog.migration_filter.currentData() == "migration_required"
    assert dialog.relationships.count() == 1
    assert dialog.current_entry.authority == "compatibility"
    _dispose_dialog(dialog, app)


def test_relationship_migration_applies_one_reviewed_modifier_role_decision(
    tmp_path,monkeypatch,
):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication,QDialog
    from core.knowledge_relationships import MODIFIER_ROLE
    from core.modifier_role_decisions import KEEP_ORDINARY
    import qt_app.relationship_workspace as workspace_module

    app=QApplication.instance() or QApplication([])
    user_relationships=tmp_path/"relationships.json"
    monkeypatch.setattr(workspace_module,"RELATIONSHIPS_PATH",user_relationships)
    knowledge=TagDatabase(tmp_path/"tags.json")
    dirty=knowledge.add_known_tag("dirty",category="dirty")
    categories=CategoryRegistry(
        "data/defaults/categories.json",tmp_path/"categories.json",
    )
    characters=CharacterDatabase(tmp_path)
    shown={}

    def choose_ordinary(self):
        self.action.setCurrentIndex(self.action.findData(KEEP_ORDINARY))
        return QDialog.Accepted

    def review_one(self):
        index=self.model.index_for_id(dirty.id)
        self.results.setCurrentIndex(index)
        self._review_selected()
        shown["report"]=self
        return QDialog.Accepted

    monkeypatch.setattr(
        workspace_module.ModifierRoleDecisionDialog,"exec",choose_ordinary,
    )
    monkeypatch.setattr(
        workspace_module.RelationshipMigrationReportDialog,"exec",review_one,
    )
    dialog=workspace_module.RelationshipWorkspaceDialog(
        knowledge,categories,characters,
    )

    dialog._review_migration()

    report=shown["report"]
    assert report.changed and dialog.changed
    assert "Reviewed decisions: 1" in report.modifier_summary.text()
    assert report.modifier_inventory.candidates[0].status=="reviewed_ordinary"
    stored=RelationshipStore(user_relationships)
    assert len(stored.relationships)==1
    relationship=next(iter(stored.relationships.values()))
    assert relationship.kind==MODIFIER_ROLE
    assert dict(relationship.details)["decision"]==KEEP_ORDINARY
    row=next(
        index for index in range(dialog.relationships.count())
        if dialog.relationships.item(index).data(Qt.UserRole)==relationship.id
    )
    dialog.relationships.setCurrentRow(row); app.processEvents()
    assert dialog.current is not None and dialog.current.id==relationship.id
    assert "Review this Modifier Role through Review Migration" in dialog.save_status.text()
    assert not dialog.type_choice.isVisibleTo(dialog)
    assert not dialog.save_button.isVisibleTo(dialog)
    assert relationship.id in dialog.preview.text()
    dialog._new_relationship(); app.processEvents()
    assert dialog.current is None
    assert dialog.type_choice.isVisibleTo(dialog)
    assert dialog.save_button.isVisibleTo(dialog)
    assert not knowledge.path.exists()
    assert not categories.user_path.exists()
    assert "Tags, Categories, Image Knowledge" in report.decision_status.text()
    report.close(); _dispose_dialog(dialog, app)


def test_relationship_migration_modifier_report_pages_large_candidate_sets(tmp_path, monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    from core import CategoryRegistry,FoundationKnowledge,TagDatabase,TagRecord
    from core.paths import DEFAULTS_DIR
    from core.relationship_workspace import RelationshipMigrationAssessment
    from qt_app.relationship_workspace import RelationshipMigrationReportDialog

    app=QApplication.instance() or QApplication([])
    categories=CategoryRegistry(
        DEFAULTS_DIR/"categories.json",tmp_path/"categories.json",
    )
    tags=TagDatabase(tmp_path/"tags.json")
    tags.tags={
        f"candidate_{index:04d}":TagRecord(
            id=f"candidate_{index:04d}",display=f"candidate {index:04d}",
            category="effects",aliases=["dirty"],
        )
        for index in range(450)
    }
    foundation=FoundationKnowledge(
        DEFAULTS_DIR/"modifiers.json",DEFAULTS_DIR/"concepts.json",
    )
    inventory=foundation.legacy_modifier_inventory(tags,categories)
    assessment=RelationshipMigrationAssessment(0,0,(),(),())

    dialog=RelationshipMigrationReportDialog(assessment,inventory)

    assert dialog.model.total_count==450
    assert dialog.model.rowCount()==200
    assert dialog.load_more.isVisibleTo(dialog)
    dialog.model.fetch_more()
    assert dialog.model.rowCount()==400
    dialog.search.setText("candidate_0449")
    app.processEvents()
    assert dialog.model.total_count==1
    assert dialog.model.rowCount()==1
    _dispose_dialog(dialog, app)


def test_modifier_role_decision_dialog_requires_an_explicit_complete_choice(
    tmp_path,monkeypatch,
):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from core import FoundationKnowledge
    from core.modifier_role_decisions import KEEP_ORDINARY,RETAIN_MODIFIER_ROLE
    from core.paths import DEFAULTS_DIR
    from qt_app.relationship_workspace import ModifierRoleDecisionDialog

    app=QApplication.instance() or QApplication([])
    categories=CategoryRegistry(
        DEFAULTS_DIR/"categories.json",tmp_path/"categories.json",
    )
    tags=TagDatabase(tmp_path/"tags.json")
    large=tags.add_known_tag("large",category="effects")
    foundation=FoundationKnowledge(
        DEFAULTS_DIR/"modifiers.json",DEFAULTS_DIR/"concepts.json",
    )
    candidate=foundation.legacy_modifier_inventory(tags,categories).candidates[0]
    choices=tuple(
        (family_id,categories.path_label(family_id))
        for family_id in categories.reusable_modifier_family_ids()
    )
    dialog=ModifierRoleDecisionDialog(candidate,choices)

    assert not dialog.apply_button.isEnabled()
    dialog.action.setCurrentIndex(dialog.action.findData(RETAIN_MODIFIER_ROLE))
    app.processEvents()
    assert dialog.family.currentData()=="size"
    assert dialog.apply_button.isEnabled()
    assert "keeps an explicit modifier role" in dialog.consequence.text()
    dialog.action.setCurrentIndex(dialog.action.findData(KEEP_ORDINARY))
    app.processEvents()
    assert not dialog.decision_form.isRowVisible(dialog.family)
    assert dialog.apply_button.isEnabled()
    assert "overrides both lexical evidence" in dialog.consequence.text()
    assert dialog.requested_family_id()==""
    assert dialog.stable_id.text()==large.id
    _dispose_dialog(dialog, app)


def test_workspace_hands_one_sided_inline_constraint_to_rules_and_automation(
    tmp_path, monkeypatch
):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    import qt_app.relationship_workspace as workspace_module

    app = QApplication.instance() or QApplication([])
    monkeypatch.setattr(workspace_module, "DEFAULTS_DIR", tmp_path)
    (tmp_path / "relationships.json").write_text(
        '{"schema_version": 1, "relationships": []}\n', encoding="utf-8"
    )
    (tmp_path / "conflicts.json").write_text('{"rules": []}\n', encoding="utf-8")
    monkeypatch.setattr(
        workspace_module,
        "RELATIONSHIPS_PATH",
        tmp_path / "user" / "relationships.json",
    )
    knowledge = TagDatabase(tmp_path / "tags.json")
    dull = knowledge.add_known_tag("dull", category="style")
    iridescent = knowledge.add_known_tag("iridescent", category="style")
    iridescent.conflicts = [dull.id]
    knowledge._rebuild_lookup()
    knowledge.save()
    categories = CategoryRegistry(
        "data/defaults/categories.json", tmp_path / "categories.json"
    )
    characters = CharacterDatabase(tmp_path)

    dialog = workspace_module.RelationshipWorkspaceDialog(
        knowledge,
        categories,
        characters,
        focus_tag_id=dull.id,
        initial_kind="scoped_constraint",
    )
    app.processEvents()

    assert dialog.relationships.count() == 1
    assert "Compatibility" in dialog.relationships.item(0).text()
    assert dialog.current_entry.authority == "compatibility"
    assert not dialog.changed
    assert not dialog.save_button.isVisibleTo(dialog)
    assert dialog.review_conflict_button.isVisibleTo(dialog)
    assert "Rules & Automation" in dialog.save_status.text()
    dialog.review_conflict_button.click()
    app.processEvents()
    assert dialog.review_conflict_rule_id == dialog.current.id
    restored = TagDatabase(knowledge.path)
    assert restored.tags[dull.id].conflicts == []
    assert restored.tags[iridescent.id].conflicts == [dull.id]
    assert not (tmp_path / "user" / "relationships.json").exists()
    _dispose_dialog(dialog, app)
