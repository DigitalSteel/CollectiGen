from __future__ import annotations

import json
import time
import zipfile
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace

import pytest

from core import (
    CategoryRegistry,CategoryWorkspaceSession,FoundationKnowledge,PatternRegistry,
    SuggestionEngine,TagDatabase,TagRecord,
    export_knowledge_pack,import_knowledge_pack,
)
from core.character_database import CharacterDatabase, CharacterRecord
from core.knowledge_relationships import (
    CATEGORY_BASE,
    ENTAILMENT,
    IDENTITY_ALIAS,
    MODIFIER_VALUE,
    SCOPED_CONSTRAINT,
    SPECIFICITY,
    KnowledgeRelationship,
    RelationshipEndpoint,
)
from core.knowledge_pack import plan_knowledge_pack_import
from core.modifier_composition import modifier_composition_relationship_id
from core.relationship_store import RelationshipStore
from core.relationship_workspace import RelationshipWorkspaceService
from core.automation_rule_conversion import RulePairAdmission, RuleConversionAdmissionError


def _workspace(tmp_path):
    defaults=tmp_path/"defaults"
    defaults.mkdir()
    defaults.joinpath("categories.json").write_text(json.dumps({
        "schema_version":2,
        "categories":[
            {"id":"appearance","name":"Appearance","color":"#204060","future_category_field":{"keep":True},"ordering":{"group":"subject_traits","priority":500,"reviewed":True}},
            {"id":"eyes","name":"Eyes","parent_id":"appearance"},
            {"id":"hair","name":"Hair","parent_id":"appearance"},
            {"id":"scene","name":"Scene","ordering":{"group":"scene","priority":200,"reviewed":True}},
        ],
    }),encoding="utf-8")
    defaults.joinpath("patterns.json").write_text(json.dumps({
        "schema_version":1,
        "patterns":[{"id":"eye_color","name":"Eye color","regex":".+ eyes","category":"eyes","future_pattern_field":"keep"}],
    }),encoding="utf-8")
    categories=CategoryRegistry(defaults/"categories.json",tmp_path/"categories.json")
    tags=TagDatabase(tmp_path/"tags.json"); tags.apply_category_ordering(categories)
    tags.add_known_tag("blue eyes",category="eyes"); tags.add_known_tag("black hair",category="hair"); tags.save()
    patterns=PatternRegistry(defaults/"patterns.json",tmp_path/"patterns.json")
    return categories,tags,patterns


def test_native_transaction_preview_includes_patterns_and_matches_saved_retirement(tmp_path):
    categories,tags,patterns=_workspace(tmp_path)
    patterns.user_extras["future_payload"]={"keep":["synthetic"]}
    removed=tags.find("blue eyes")
    session=CategoryWorkspaceSession(tags,categories,patterns)
    session.remove_tags((removed.id,))
    before={path:(path.read_bytes() if path.exists() else None)
        for path in (tags.path,categories.user_path,patterns.user_path)}
    with pytest.raises(ValueError,match="limited to Categories"):
        session.transaction_payloads()
    payloads=session.transaction_payloads(include_patterns=True)
    assert set(payloads)==set(before)
    assert payloads[patterns.user_path]==patterns.user_payload()
    assert {path:(path.read_bytes() if path.exists() else None) for path in before}==before
    assert removed.id in tags.tags  # Preview does not publish staged retirement.
    session.save()
    assert {path:json.loads(path.read_bytes()) for path in payloads}==payloads
    assert removed.id not in TagDatabase(tags.path).tags


def test_native_transaction_preview_payloads_are_detached_from_live_authority(tmp_path):
    categories,tags,patterns=_workspace(tmp_path)
    patterns.user_extras["future_payload"]={"keep":["synthetic"]}
    tags._payload_extras["future_payload"]={"keep":["synthetic"]}
    session=CategoryWorkspaceSession(tags,categories,patterns)
    session.remove_tags((tags.find("blue eyes").id,))
    payloads=session.transaction_payloads(include_patterns=True)
    payloads[patterns.user_path]["future_payload"]["keep"].append("changed preview")
    payloads[tags.path]["future_payload"]["keep"].append("changed preview")
    assert patterns.user_extras["future_payload"]=={"keep":["synthetic"]}
    assert tags._payload_extras["future_payload"]=={"keep":["synthetic"]}
    assert session.transaction_payloads(include_patterns=True)[patterns.user_path]["future_payload"]=={"keep":["synthetic"]}


def test_pattern_storage_preview_reuses_writer_and_preserves_unknown_fields(tmp_path):
    from core.pattern_registry import PatternRecord
    categories,tags,patterns=_workspace(tmp_path)
    patterns.user_extras["future_payload"]={"keep":["synthetic"]}
    patterns.patterns["custom"]=PatternRecord(id="custom",name="Custom",regex=".*",category="eyes",
        source="user",extras={"future_nested":{"keep":["synthetic"]}})
    payload=patterns.user_payload()
    patterns.save_user()
    assert json.loads(patterns.user_path.read_bytes())==payload
    payload["future_payload"]["keep"].clear()
    payload["patterns"][0]["future_nested"]["keep"].clear()
    assert patterns.user_extras["future_payload"]=={"keep":["synthetic"]}
    assert patterns.patterns["custom"].extras["future_nested"]=={"keep":["synthetic"]}


def test_native_transaction_preview_represents_relationship_absence(tmp_path):
    categories,tags,patterns=_workspace(tmp_path)
    path=tags.path.with_name("relationships.json")
    _write_relationships(path)
    session=CategoryWorkspaceSession(tags,categories,patterns)
    session.remove_tags((tags.find("blue eyes").id,))
    # Component fixture for the writer's existing supported absence branch.
    session._state.relationship_file_exists=False
    payloads=session.transaction_payloads(include_patterns=True)
    assert path in payloads and payloads[path] is None
    session.save()
    assert not path.exists()
    assert {target:(json.loads(target.read_bytes()) if target.exists() else None)
        for target in payloads}==payloads


def _tree_item_for_key(tree,key):
    pending=[tree.topLevelItem(index) for index in range(tree.topLevelItemCount())]
    while pending:
        item=pending.pop()
        if item.data(0,0x0100)==key:return item
        pending.extend(item.child(index) for index in range(item.childCount()))
    raise AssertionError(f"Tree item {key!r} was not found")


def _write_relationships(path, *relationships, **extras):
    path.write_text(json.dumps({
        **extras,
        "schema_version":1,
        "relationships":[item.to_dict() for item in relationships],
    }),encoding="utf-8")


def test_prepared_workspace_defers_initial_category_details(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from qt_app.category_workspace import (
        CategoryWorkspace,prepare_category_structure_search_index,
    )

    app=QApplication.instance() or QApplication([])
    categories,tags,patterns=_workspace(tmp_path)
    session=CategoryWorkspaceSession(
        tags,categories,patterns,publish_live_authority=False,
    )
    structure_index=prepare_category_structure_search_index(session,tags)
    workspace=CategoryWorkspace(
        tags,categories,patterns,prepared_session=session,
        defer_initial_details=True,defer_sequence=True,
        prepared_structure_search_index=structure_index,
    )
    workspace.show(); app.processEvents()
    try:
        assert workspace.selected_key is None
        assert workspace.structure_tree.currentItem() is None
        assert workspace.detail_title.text()=="Choose a category"
        assert workspace._structure_search_cache[3] is structure_index[0]

        workspace.structure_tree.setCurrentItem(
            _tree_item_for_key(workspace.structure_tree,("category","eyes"))
        )
        app.processEvents()

        assert workspace.selected_key==("category","eyes")
        assert [
            chip.stable_id for chip in workspace.membership_chips._chips
        ]==[tags.find("blue eyes").id]
    finally:
        workspace.close(); app.processEvents()


def test_workspace_session_reuses_exact_shared_relationship_stores(tmp_path):
    categories,tags,patterns=_workspace(tmp_path)
    workspace=RelationshipWorkspaceService(
        categories.default_path.with_name("relationships.json"),
        tags.path.with_name("relationships.json"),
        tags=tags,
    )
    tags._app_relationship_workspace=workspace

    session=CategoryWorkspaceSession(
        tags,categories,patterns,publish_live_authority=False,
    )

    assert session.default_relationships is workspace.default_store
    assert session.user_relationships is workspace.user_store


def test_bound_category_reload_keeps_rule_pair_admission(tmp_path):
    categories, _tags, patterns = _workspace(tmp_path)
    admission = RulePairAdmission(tmp_path)
    tags = TagDatabase(admission.knowledge_path, rule_pair_admission=admission)
    tags.apply_category_ordering(categories)
    source = CategoryWorkspaceSession(tags, categories, patterns)
    prepared = source.prepare_detached_reload()
    assert prepared is not None
    _snapshot, reloaded = prepared
    assert reloaded.live_tags.rule_pair_admission is admission


def test_bound_category_save_holds_pending_rule_conversion_before_backups(tmp_path):
    categories, _tags, patterns = _workspace(tmp_path)
    admission = RulePairAdmission(tmp_path)
    tags = TagDatabase(admission.knowledge_path, rule_pair_admission=admission)
    tags.apply_category_ordering(categories)
    source = CategoryWorkspaceSession(tags, categories, patterns)
    source.update_category("eyes", name="Eyes", parent_id="appearance",
                           description="Reviewed eye features")
    originals = {path: path.read_bytes() if path.exists() else None
                 for path in (tags.path, categories.user_path, patterns.user_path)}
    admission.pending_root.mkdir()
    (admission.pending_root / "unreviewed.json").write_text("{}", encoding="utf-8")

    with pytest.raises(RuleConversionAdmissionError, match="recovery is pending"):
        source.save()

    assert source.has_changes
    assert not (tmp_path / "backups" / "category-workspace").exists()
    assert {path: path.read_bytes() if path.exists() else None
            for path in originals} == originals


def test_bound_category_save_keeps_exclusion_through_write_and_rollback(tmp_path, monkeypatch):
    from core import tag_order_workspace as workspace_module
    categories, _tags, patterns = _workspace(tmp_path)
    admission = RulePairAdmission(tmp_path)
    tags = TagDatabase(admission.knowledge_path, rule_pair_admission=admission)
    tags.apply_category_ordering(categories)
    source = CategoryWorkspaceSession(tags, categories, patterns)
    source.update_category("eyes", name="Eyes", parent_id="appearance",
                           description="Reviewed eye features")
    before = {path: path.read_bytes() if path.exists() else None
              for path in (tags.path, categories.user_path, patterns.user_path)}
    original_admit = RulePairAdmission.admit
    original_category_save = categories.save_user
    original_restore = workspace_module._atomic_bytes
    depth = 0
    saw_write = saw_restore = False

    @contextmanager
    def tracked_admit(bound):
        nonlocal depth
        with original_admit(bound):
            depth += 1
            try:
                yield
            finally:
                depth -= 1

    def category_save(*args, **kwargs):
        nonlocal saw_write
        assert depth > 0
        saw_write = True
        return original_category_save(*args, **kwargs)

    def failing_tag_save():
        assert depth > 0
        raise RuntimeError("synthetic Tag write failure")

    def restore_under_exclusion(*args, **kwargs):
        nonlocal saw_restore
        assert depth > 0
        saw_restore = True
        return original_restore(*args, **kwargs)

    monkeypatch.setattr(RulePairAdmission, "admit", tracked_admit)
    monkeypatch.setattr(categories, "save_user", category_save)
    monkeypatch.setattr(tags, "save", failing_tag_save)
    monkeypatch.setattr(workspace_module, "_atomic_bytes", restore_under_exclusion)
    with pytest.raises(RuntimeError, match="synthetic Tag write failure"):
        source.save()
    assert depth == 0 and saw_write and saw_restore and source.has_changes
    assert {path: path.read_bytes() if path.exists() else None for path in before} == before


def test_direct_category_workspace_refuses_pending_conversion_before_recovery(tmp_path, monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    from qt_app import category_workspace as workspace_ui
    app = QApplication.instance() or QApplication([])
    categories, _tags, patterns = _workspace(tmp_path)
    admission = RulePairAdmission(tmp_path)
    tags = TagDatabase(admission.knowledge_path, rule_pair_admission=admission)
    admission.pending_root.mkdir()
    (admission.pending_root / "unreviewed.json").write_text("{}", encoding="utf-8")
    monkeypatch.setattr(workspace_ui.TagIdentityMergeService, "recover_interrupted",
                        lambda *_args: pytest.fail("Recovery must not start before admission."))
    with pytest.raises(RuleConversionAdmissionError, match="recovery is pending"):
        workspace_ui.CategoryWorkspace(tags, categories, patterns)
    app.processEvents()


def test_category_recovery_refuses_pending_rule_conversion_without_restore(tmp_path):
    target = tmp_path / "tags.json"
    target.write_bytes(b"current knowledge")
    backup = tmp_path / "backups" / "category-workspace" / "interrupted"
    backup.mkdir(parents=True)
    (backup / "0_tags.json").write_bytes(b"previous knowledge")
    manifest_path = backup / "recovery.json"
    manifest = {"status": "pending", "files": [{
        "target": str(target.resolve()), "backup": "0_tags.json", "existed": True,
    }]}
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    admission = RulePairAdmission(tmp_path)
    admission.pending_root.mkdir()
    (admission.pending_root / "unreviewed.json").write_text("{}", encoding="utf-8")

    with pytest.raises(RuleConversionAdmissionError, match="recovery is pending"):
        CategoryWorkspaceSession.recover_interrupted(tmp_path)

    assert target.read_bytes() == b"current knowledge"
    assert json.loads(manifest_path.read_text(encoding="utf-8"))["status"] == "pending"


def test_color_policies_are_dynamic_bounded_and_forward_compatible(tmp_path):
    categories,tags,patterns=_workspace(tmp_path)
    session=CategoryWorkspaceSession(tags,categories,patterns)
    session.update_category("eyes",name="Eyes",parent_id="appearance",description="Eye traits",color_policy="parent_lighter")
    # Use a registry-shaped staged view to exercise the same policy resolver used by chips.
    staged=CategoryRegistry(categories.default_path,tmp_path/"staged.json")
    staged.categories=session._state.categories
    color,source,depth,policy=staged.effective_color("eyes")
    assert color.startswith("#") and color!="#204060"
    assert (source,depth,policy)==("appearance",1,"parent_lighter")
    pupil=session.create_category("Pupil",parent_id="eyes",color_policy="parent")
    pupil_color,pupil_source,pupil_depth,pupil_policy=session.effective_color(pupil.id)
    sparkle=session.create_category("Eye sparkle",parent_id=pupil.id,color_policy="parent_lighter")
    sparkle_color,sparkle_source,sparkle_depth,_=session.effective_color(sparkle.id)
    assert (pupil_color,pupil_source,pupil_depth,pupil_policy)==(color,"appearance",2,"parent")
    assert sparkle_source=="appearance" and sparkle_depth==3 and sparkle_color not in {color,pupil_color}
    session.save()

    restored=CategoryRegistry(categories.default_path,categories.user_path)
    eyes=restored.get("eyes")
    assert eyes.color_policy=="parent_lighter"
    assert restored.get("appearance").extras["future_category_field"]=={"keep":True}


def test_category_base_tag_and_sensitivity_inherit_by_default_and_round_trip(tmp_path):
    categories,tags,patterns=_workspace(tmp_path); base=tags.find("blue eyes")
    session=CategoryWorkspaceSession(tags,categories,patterns)
    session.update_category(
        "appearance",name="Appearance",parent_id=None,color=categories.get("appearance").color,
        color_policy=categories.get("appearance").color_policy,base_tag_id=base.id,base_tag_policy="own",
        base_member_scope="descendants",
        sensitivity_rating="questionable",sensitivity_policy="own",
    )
    action=session._state.actions[-1]
    assert set(action["dependency_tag_ids"])==set(tags.tags)
    child=session.create_category("Face details",parent_id="appearance")
    grandchild=session.create_category("Cheeks",parent_id=child.id)

    assert child.base_tag_policy==grandchild.base_tag_policy=="inherit"
    assert child.sensitivity_policy==grandchild.sensitivity_policy=="inherit"
    assert session.effective_base_tag(grandchild.id)==(base.id,"appearance","inherit")
    assert session.effective_sensitivity(grandchild.id)==("questionable","appearance","inherit")
    session.update_category(
        child.id,name=child.name,parent_id=child.parent_id,color_policy=child.color_policy,
        base_tag_policy="none",sensitivity_rating="general",sensitivity_policy="own",
    )
    assert session.effective_base_tag(grandchild.id)==("",None,"inherit")
    assert session.effective_sensitivity(grandchild.id)==("general",child.id,"inherit")
    session.save()

    restored=CategoryRegistry(categories.default_path,categories.user_path)
    stored_payload=json.loads(
        categories.user_path.read_text(encoding="utf-8")
    )
    stored_appearance=next(
        item for item in stored_payload["categories"]
        if item["id"]=="appearance"
    )
    assert "base_tag_id" not in stored_appearance
    assert "base_tag_policy" not in stored_appearance
    restored.configure_category_base_authority(
        RelationshipStore(tmp_path/"relationships.json").relationships.values(),
    )
    appearance_base=restored.direct_category_base("appearance")
    child_base=restored.direct_category_base(child.id)
    assert appearance_base.policy=="own" and appearance_base.base_tag_id==base.id
    assert child_base.policy=="none"
    assert restored.get(child.id).sensitivity_rating=="general"
    assert stored_payload["schema_version"]==CategoryRegistry.SCHEMA_VERSION
    from core import ExportProfile,ImageAnnotation,effective_rating
    annotation=ImageAnnotation("sample.png",sdxl_tags=[base.display])
    assert effective_rating(annotation,tags,restored)=="questionable"
    assert not ExportProfile(maximum_content_rating="sensitive").includes(annotation,tags,restored)


def test_category_base_member_scope_defaults_direct_and_round_trips(tmp_path):
    from core.category_base_relationships import category_base_relationship_id

    categories,tags,patterns=_workspace(tmp_path)
    base=tags.find("blue eyes")
    session=CategoryWorkspaceSession(tags,categories,patterns)
    appearance=session.get("appearance")
    session.update_category(
        appearance.id,name=appearance.name,parent_id=appearance.parent_id,
        description=appearance.description,color=appearance.color,
        color_policy=appearance.color_policy,base_tag_id=base.id,
        base_tag_policy="own",
    )

    direct=session.direct_category_base("appearance")
    assert direct.member_scope=="direct" and direct.scope_reviewed
    assert session.effective_base_tag("appearance")==(
        base.id,"appearance","own",
    )
    assert session.effective_base_tag("eyes")==('',None,'inherit')

    session.update_category(
        appearance.id,name=appearance.name,parent_id=appearance.parent_id,
        description=appearance.description,color=appearance.color,
        color_policy=appearance.color_policy,base_tag_id=base.id,
        base_tag_policy="own",base_member_scope="descendants",
    )
    assert session.effective_base_tag("eyes")==(
        base.id,"appearance","inherit",
    )
    session.save(category_details_only=True,preserve_history=True)

    stored=RelationshipStore(tmp_path/"relationships.json").relationships[
        category_base_relationship_id("appearance")
    ]
    assert dict(stored.details)["member_scope"]=="descendants"

    assert session.undo()
    session.save(category_details_only=True,preserve_history=True)
    restored=RelationshipStore(tmp_path/"relationships.json").relationships[
        category_base_relationship_id("appearance")
    ]
    assert dict(restored.details)["member_scope"]=="direct"


def test_category_base_details_save_is_canonical_atomic_and_suppresses_stale_projection(
    tmp_path,
):
    from core.category_base_relationships import category_base_relationship_id

    categories,tags,patterns=_workspace(tmp_path)
    selected=tags.find("blue eyes")
    stale=tags.find("black hair")
    session=CategoryWorkspaceSession(tags,categories,patterns)
    appearance=session.get("appearance")
    session.update_category(
        appearance.id,name=appearance.name,parent_id=appearance.parent_id,
        description=appearance.description,color=appearance.color,
        color_policy=appearance.color_policy,base_tag_id=selected.id,
        base_tag_policy="own",
    )

    saved=session.save(category_details_only=True)
    relationship_id=category_base_relationship_id("appearance")
    stored=RelationshipStore(tmp_path/"relationships.json")
    assert stored.relationships[relationship_id].target_endpoints[0].id==selected.id
    assert saved.backup_directory.joinpath("recovery.json").exists()

    payload=json.loads(categories.user_path.read_text(encoding="utf-8"))
    projected=next(item for item in payload["categories"] if item["id"]=="appearance")
    projected["base_tag_id"]=stale.id
    projected["base_tag_policy"]="own"
    categories.user_path.write_text(
        json.dumps(payload,indent=2)+"\n",encoding="utf-8",
    )
    stale_categories=CategoryRegistry(categories.default_path,categories.user_path)
    stale_tags=TagDatabase(tags.path); stale_tags.apply_category_ordering(stale_categories)
    canonical=CategoryWorkspaceSession(stale_tags,stale_categories,patterns)
    assert canonical.effective_base_tag("appearance")==(
        selected.id,"appearance","own",
    )

    current=canonical.get("appearance")
    canonical.update_category(
        current.id,name=current.name,parent_id=current.parent_id,
        description=current.description,color=current.color,
        color_policy=current.color_policy,base_tag_policy="none",
    )
    canonical.save(category_details_only=True)
    restored=CategoryRegistry(categories.default_path,categories.user_path)
    assert restored.get("appearance").base_tag_id==""
    disabled=RelationshipStore(tmp_path/"relationships.json").relationships[
        relationship_id
    ]
    assert disabled.disabled
    assert dict(disabled.details)["policy"]=="none"
    assert disabled.target_endpoints[0].id==selected.id


def test_reviewed_category_base_candidate_is_revalidated_atomic_and_undoable(tmp_path):
    from core.category_base_relationships import category_base_relationship_id

    categories,tags,patterns=_workspace(tmp_path)
    anchor=tags.add_known_tag("Eyes",category="eyes"); tags.save()
    session=CategoryWorkspaceSession(tags,categories,patterns)

    plan=session.preview_category_base_application(
        "eyes",anchor.id,expected_match_basis="stable_id",
    )
    assert plan.evidence_label=="Stable ID equals Category ID"
    assert plan.direct_member_count==2
    assert plan.affected_direct_member_count==1
    assert plan.descendant_category_count==0

    session.apply_category_base_application(plan)
    assert session.effective_base_tag("eyes")==(
        anchor.id,"eyes","own",
    )
    saved=session.save(category_details_only=True,preserve_history=True)
    assert saved.backup_directory.joinpath("recovery.json").exists()
    relationship_id=category_base_relationship_id("eyes")
    relationship=RelationshipStore(tmp_path/"relationships.json").relationships[
        relationship_id
    ]
    assert not relationship.disabled
    assert relationship.target_endpoints[0].id==anchor.id
    assert dict(relationship.details)["member_scope"]=="direct"

    assert session.undo() and session.last_history_target_was_saved
    session.save(category_details_only=True,preserve_history=True)
    assert relationship_id not in RelationshipStore(
        tmp_path/"relationships.json",
    ).relationships


def test_reviewed_category_base_candidate_rejects_changed_preview(tmp_path):
    categories,tags,patterns=_workspace(tmp_path)
    anchor=tags.add_known_tag("Eyes",category="eyes"); tags.save()
    session=CategoryWorkspaceSession(tags,categories,patterns)
    plan=session.preview_category_base_application("eyes",anchor.id)
    session._state.tags[anchor.id].display="Eyes revised"

    with pytest.raises(RuntimeError,match="changed after preview"):
        session.apply_category_base_application(plan)

    direct=session.direct_category_base("eyes")
    assert direct is not None and not direct.represented


def test_held_descendant_category_base_candidate_requires_explicit_scope(
    tmp_path,
):
    categories,tags,patterns=_workspace(tmp_path)
    anchor=tags.add_known_tag("Appearance",category="appearance"); tags.save()
    session=CategoryWorkspaceSession(tags,categories,patterns)

    with pytest.raises(ValueError,match="descendant Categories"):
        session.preview_category_base_application("appearance",anchor.id)

    direct=session.preview_category_base_application(
        "appearance",anchor.id,member_scope="direct",
        allow_broader_review=True,
    )
    assert direct.effective_target_unchanged
    assert direct.scope_label=="Direct members only"
    assert direct.descendant_category_count==2
    assert direct.descendant_member_count==2
    assert direct.affected_descendant_member_count==0
    assert direct.changed_effective_base_count==2

    descendants=session.preview_category_base_application(
        "appearance",anchor.id,member_scope="descendants",
        allow_broader_review=True,
    )
    assert descendants.scope_label=="Direct and descendant members"
    assert descendants.affected_descendant_member_count==2
    assert descendants.changed_effective_base_count==0

    session.apply_category_base_application(descendants)
    assert session.effective_base_tag("eyes")==(
        anchor.id,"appearance","inherit",
    )


def test_held_new_target_category_base_candidate_requires_broader_review(
    tmp_path,
):
    categories,tags,patterns=_workspace(tmp_path)
    target=tags.add_known_tag("ocular",category="eyes")
    target.aliases.append("Eyes"); tags._rebuild_lookup(); tags.save()
    session=CategoryWorkspaceSession(tags,categories,patterns)

    with pytest.raises(ValueError,match="change the effective Base target"):
        session.preview_category_base_application("eyes",target.id)

    plan=session.preview_category_base_application(
        "eyes",target.id,member_scope="direct",allow_broader_review=True,
    )
    assert not plan.effective_target_unchanged
    assert plan.descendant_category_count==0
    assert plan.changed_effective_base_count==1

    session.apply_category_base_application(plan)
    direct=session.direct_category_base("eyes")
    assert direct.base_tag_id==target.id
    assert direct.member_scope=="direct"


def test_held_category_base_candidate_rejects_changed_branch_preview(tmp_path):
    categories,tags,patterns=_workspace(tmp_path)
    anchor=tags.add_known_tag("Appearance",category="appearance"); tags.save()
    session=CategoryWorkspaceSession(tags,categories,patterns)
    plan=session.preview_category_base_application(
        "appearance",anchor.id,member_scope="descendants",
        allow_broader_review=True,
    )
    moved=next(
        record for record in session._state.tags.values()
        if record.category=="eyes"
    )
    moved.category="scene"

    with pytest.raises(RuntimeError,match="changed after preview"):
        session.apply_category_base_application(plan)

    direct=session.direct_category_base("appearance")
    assert direct is not None and not direct.represented


def test_held_category_base_branch_preview_is_bounded_at_twenty_thousand_tags(
    tmp_path,
):
    categories,tags,patterns=_workspace(tmp_path)
    anchor=tags.add_known_tag("Appearance",category="appearance")
    for index in range(20_000):
        record=TagRecord(
            f"category_base_scale_{index:05d}",
            f"category base scale {index:05d}",category="eyes",
        )
        tags.tags[record.id]=record
    tags._rebuild_lookup(); tags.save()
    session=CategoryWorkspaceSession(tags,categories,patterns)

    started=time.perf_counter()
    plan=session.preview_category_base_application(
        "appearance",anchor.id,member_scope="descendants",
        allow_broader_review=True,
    )
    elapsed=time.perf_counter()-started

    assert plan.descendant_member_count==20_002
    assert plan.affected_descendant_member_count==20_002
    assert elapsed<5.0


def test_editing_legacy_projected_category_promotes_canonical_base_authority(
    tmp_path,
):
    from core.category_base_relationships import category_base_relationship_id

    categories,tags,patterns=_workspace(tmp_path)
    base=tags.find("blue eyes")
    payload={
        "schema_version":5,
        "categories":[{
            "id":"appearance","name":"Appearance","description":"Legacy",
            "base_tag_id":base.id,"base_tag_policy":"own",
        }],
    }
    categories.user_path.write_text(
        json.dumps(payload,indent=2)+"\n",encoding="utf-8",
    )
    categories=CategoryRegistry(categories.default_path,categories.user_path)
    tags=TagDatabase(tags.path); tags.apply_category_ordering(categories)
    session=CategoryWorkspaceSession(tags,categories,patterns)
    legacy=session.get("appearance")

    session.update_category(
        legacy.id,name=legacy.name,parent_id=legacy.parent_id,
        description="Reviewed legacy category",color=legacy.color,
        color_policy=legacy.color_policy,base_tag_id=legacy.base_tag_id,
        base_tag_policy=legacy.base_tag_policy,
    )
    session.save(category_details_only=True)

    relationship=RelationshipStore(tmp_path/"relationships.json").relationships[
        category_base_relationship_id("appearance")
    ]
    assert not relationship.disabled
    assert relationship.target_endpoints[0].id==base.id
    assert dict(relationship.details)["member_scope"]=="descendants"


def test_reviewing_legacy_canonical_scope_makes_it_explicit(tmp_path):
    from core.category_base_relationships import category_base_relationship_id

    categories,tags,patterns=_workspace(tmp_path)
    base=tags.find("blue eyes")
    relationship=KnowledgeRelationship(
        id=category_base_relationship_id("appearance"),kind=CATEGORY_BASE,
        endpoints=(
            RelationshipEndpoint("category","appearance","Appearance"),
            RelationshipEndpoint("tag",base.id,base.display),
        ),
        directed=True,scope="organization",reviewed=True,source="legacy user",
        details=(("policy","own"),),layer="user",
    )
    _write_relationships(tmp_path/"relationships.json",relationship)
    session=CategoryWorkspaceSession(tags,categories,patterns)
    current=session.direct_category_base("appearance")
    assert current.member_scope=="descendants" and not current.scope_reviewed

    appearance=session.get("appearance")
    session.update_category(
        appearance.id,name=appearance.name,parent_id=appearance.parent_id,
        description=appearance.description,color=appearance.color,
        color_policy=appearance.color_policy,base_tag_id=base.id,
        base_tag_policy="own",base_member_scope="descendants",
    )
    assert session.has_changes
    session.save(category_details_only=True)

    reviewed=RelationshipStore(tmp_path/"relationships.json").relationships[
        relationship.id
    ]
    assert dict(reviewed.details)["member_scope"]=="descendants"


def test_category_editor_reviews_unchanged_legacy_scope_and_autosaves(
    monkeypatch,tmp_path,
):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from qt_app.category_workspace import CategoryWorkspace
    from core.category_base_relationships import category_base_relationship_id

    class ImmediatePool:
        @staticmethod
        def start(task):task.run()

    app=QApplication.instance() or QApplication([])
    categories,tags,patterns=_workspace(tmp_path)
    base=tags.find("blue eyes")
    relationship=KnowledgeRelationship(
        id=category_base_relationship_id("appearance"),kind=CATEGORY_BASE,
        endpoints=(
            RelationshipEndpoint("category","appearance","Appearance"),
            RelationshipEndpoint("tag",base.id,base.display),
        ),
        directed=True,scope="organization",reviewed=True,source="legacy user",
        details=(("policy","own"),),layer="user",
    )
    _write_relationships(tmp_path/"relationships.json",relationship)
    workspace=CategoryWorkspace(
        tags,categories,patterns,image_index_provider=lambda:None,
        pool=ImmediatePool(),
    )
    workspace.show(); app.processEvents()
    try:
        workspace.selected_key=("category","appearance")
        workspace._show_details(workspace.selected_key); app.processEvents()
        assert workspace.category_base_scope.currentData()=="descendants"
        assert "legacy scope preserved" in workspace.base_policy_status.text()

        index=workspace.category_base_scope.currentIndex()
        workspace.category_base_scope.activated.emit(index); app.processEvents()

        stored=RelationshipStore(tmp_path/"relationships.json").relationships[
            relationship.id
        ]
        assert dict(stored.details)["member_scope"]=="descendants"
        assert "legacy scope preserved" not in workspace.base_policy_status.text()
    finally:
        workspace.close(); app.processEvents()


def test_schema_v6_preserves_unrepresented_legacy_category_base_projection(
    tmp_path,
):
    categories,tags,_patterns=_workspace(tmp_path)
    base=tags.find("blue eyes")
    appearance=categories.get("appearance")
    categories.update(
        appearance.id,name=appearance.name,parent_id=appearance.parent_id,
        description="Legacy projection",color=appearance.color,
        color_policy=appearance.color_policy,base_tag_id=base.id,
        base_tag_policy="own",
    )

    payload=json.loads(categories.user_path.read_text(encoding="utf-8"))
    stored=next(
        item for item in payload["categories"] if item["id"]==appearance.id
    )
    assert payload["schema_version"]==CategoryRegistry.SCHEMA_VERSION
    assert stored["base_tag_id"]==base.id
    assert stored["base_tag_policy"]=="own"


@pytest.mark.parametrize("operation",("merge","delete"))
def test_category_merge_and_delete_retire_canonical_base_authority(
    tmp_path,operation,
):
    from core.category_base_relationships import category_base_relationship_id

    categories,tags,patterns=_workspace(tmp_path)
    base=tags.find("blue eyes")
    session=CategoryWorkspaceSession(tags,categories,patterns)
    custom=session.create_category(
        "Custom eyes",parent_id="appearance",base_tag_id=base.id,
        base_tag_policy="own",
    )
    session.save()

    categories=CategoryRegistry(categories.default_path,categories.user_path)
    tags=TagDatabase(tags.path); tags.apply_category_ordering(categories)
    patterns=PatternRegistry(patterns.default_path,patterns.user_path)
    session=CategoryWorkspaceSession(tags,categories,patterns)
    if operation=="merge":
        session.merge_categories("eyes",(custom.id,))
    else:
        session.delete_category(custom.id)
    session.save()

    relationship=RelationshipStore(tmp_path/"relationships.json").relationships[
        category_base_relationship_id(custom.id)
    ]
    assert relationship.disabled
    assert dict(relationship.details)["policy"]=="none"
    assert relationship.target_endpoints[0].id==base.id


def test_restore_category_default_clears_personal_base_authority(tmp_path):
    from core.category_base_relationships import category_base_relationship_id

    categories,tags,patterns=_workspace(tmp_path)
    shipped=tags.find("blue eyes")
    personal=tags.find("black hair")
    default_payload=json.loads(categories.default_path.read_text(encoding="utf-8"))
    appearance=next(
        item for item in default_payload["categories"]
        if item["id"]=="appearance"
    )
    appearance["base_tag_id"]=shipped.id
    appearance["base_tag_policy"]="own"
    categories.default_path.write_text(
        json.dumps(default_payload,indent=2)+"\n",encoding="utf-8",
    )
    relationship_id=category_base_relationship_id("appearance")
    default_relationship=KnowledgeRelationship(
        id=relationship_id,kind=CATEGORY_BASE,
        endpoints=(
            RelationshipEndpoint("category","appearance","Appearance"),
            RelationshipEndpoint("tag",shipped.id,shipped.display),
        ),
        directed=True,scope="organization",reviewed=True,
        source="test default",details=(("policy","own"),),layer="default",
    )
    _write_relationships(
        categories.default_path.with_name("relationships.json"),
        default_relationship,
    )

    categories=CategoryRegistry(categories.default_path,categories.user_path)
    tags=TagDatabase(tags.path); tags.apply_category_ordering(categories)
    session=CategoryWorkspaceSession(tags,categories,patterns)
    record=session.get("appearance")
    session.update_category(
        record.id,name=record.name,parent_id=record.parent_id,
        description=record.description,color=record.color,
        color_policy=record.color_policy,base_tag_id=personal.id,
        base_tag_policy="own",
    )
    session.save(category_details_only=True)
    assert RelationshipStore(tmp_path/"relationships.json").relationships[
        relationship_id
    ].target_endpoints[0].id==personal.id

    session.restore_category_default("appearance")
    session.save(category_details_only=True)
    assert relationship_id not in RelationshipStore(
        tmp_path/"relationships.json",
    ).relationships
    restored_categories=CategoryRegistry(
        categories.default_path,categories.user_path,
    )
    restored_tags=TagDatabase(tags.path); restored_tags.apply_category_ordering(
        restored_categories,
    )
    restored=CategoryWorkspaceSession(restored_tags,restored_categories,patterns)
    assert restored.effective_base_tag("appearance")==(
        shipped.id,"appearance","own",
    )


def test_category_base_details_failure_rolls_back_projection_and_authority(
    monkeypatch,tmp_path,
):
    import core.tag_order_workspace as workspace_module

    categories,tags,patterns=_workspace(tmp_path)
    before_categories=(
        categories.user_path.read_bytes()
        if categories.user_path.exists() else None
    )
    relationship_path=tmp_path/"relationships.json"
    session=CategoryWorkspaceSession(tags,categories,patterns)
    record=session.get("appearance")
    base=tags.find("blue eyes")
    session.update_category(
        record.id,name=record.name,parent_id=record.parent_id,
        description=record.description,color=record.color,
        color_policy=record.color_policy,base_tag_id=base.id,
        base_tag_policy="own",
    )
    original_atomic=workspace_module._atomic_text

    def fail_relationship(path,text):
        if Path(path)==relationship_path:
            raise OSError("simulated Category Base relationship failure")
        return original_atomic(path,text)

    monkeypatch.setattr(workspace_module,"_atomic_text",fail_relationship)
    with pytest.raises(OSError,match="Category Base relationship failure"):
        session.save(category_details_only=True)

    assert (
        categories.user_path.read_bytes()
        if categories.user_path.exists() else None
    )==before_categories
    assert not relationship_path.exists()
    assert categories.effective_base_tag("appearance")==('',None,'none')
    assert session.effective_base_tag("appearance")==(
        base.id,"appearance","own",
    )


def test_tags_inherit_category_base_and_sensitivity_without_persisting_overrides(tmp_path):
    from core import ContentSensitivity,effective_tag_sensitivity

    categories,tags,patterns=_workspace(tmp_path); anchor=tags.find("blue eyes"); member=tags.find("black hair")
    categories.update(
        "appearance",name="Appearance",parent_id=None,color=categories.get("appearance").color,
        color_policy=categories.get("appearance").color_policy,base_tag_id=anchor.id,base_tag_policy="own",
        sensitivity_rating="questionable",sensitivity_policy="own",
    )
    assert tags.effective_base_tag(member,categories)==(anchor.id,"appearance","inherited")
    assert tags.effective_base_tag(anchor,categories)==("","appearance","anchor")
    assert effective_tag_sensitivity(member,categories)==("questionable","appearance","inherited")
    assert member.parent_id is None and member.content_sensitivity.minimum_rating==""

    member.parent_id=anchor.id
    member.content_sensitivity=ContentSensitivity("explicit",[],1.0,"reviewed")
    assert tags.effective_base_tag(member,categories)==(anchor.id,None,"explicit")
    assert effective_tag_sensitivity(member,categories)==("explicit",None,"explicit")

    member.parent_id=None
    member.content_sensitivity=ContentSensitivity("",[],1.0,"intentionally_unclassified")
    assert effective_tag_sensitivity(member,categories)==("",None,"explicit_none")


def test_member_broader_tag_reset_is_scoped_previewed_atomic_and_undoable(tmp_path):
    categories,tags,patterns=_workspace(tmp_path)
    anchor=tags.find("blue eyes")
    direct=tags.add_known_tag("green eyes",category="eyes")
    child=categories.add("Iris details",parent_id="eyes")
    descendant=tags.add_known_tag("violet iris",category=child.id)
    explicit=tags.find("black hair")
    categories.update(
        "eyes",name="Eyes",parent_id="appearance",color_policy="parent_lighter",
        base_tag_id=anchor.id,base_tag_policy="own",
    )
    direct.parent_id=explicit.id
    descendant.parent_id=explicit.id
    tags.save()
    session=CategoryWorkspaceSession(tags,categories,patterns)

    direct_plan=session.preview_member_broader_tag_reset("eyes")
    direct_row=next(row for row in direct_plan.rows if row.tag_id==direct.id)
    assert direct_plan.reset_tag_ids==(direct.id,)
    assert (direct_row.scope,direct_row.status,direct_row.authority)==(
        "direct","override","compatibility",
    )
    assert direct_row.result_base_id==anchor.id and direct_row.result_kind=="inherited"
    assert descendant.id not in direct_plan.reset_tag_ids

    applied=session.reset_member_broader_tag_overrides(direct_plan)
    assert applied==direct_plan
    assert session._state.tags[direct.id].parent_id is None
    assert session._state.tags[descendant.id].parent_id==explicit.id
    assert session._state.relationship_file_exists
    session.save(preserve_history=True)
    restored=TagDatabase(tags.path)
    restored_categories=CategoryRegistry(categories.default_path,categories.user_path)
    assert restored.effective_base_tag(restored.tags[direct.id],restored_categories)==(
        anchor.id,"eyes","inherited",
    )
    assert restored.tags[descendant.id].parent_id==explicit.id

    assert session.undo() and session.last_history_target_was_saved
    session.save(preserve_history=True)
    assert TagDatabase(tags.path).tags[direct.id].parent_id==explicit.id
    assert session.redo() and session.last_history_target_was_saved
    session.save(preserve_history=True)
    assert TagDatabase(tags.path).tags[direct.id].parent_id is None


def test_member_broader_tag_reset_discloses_descendants_ambiguity_and_no_ops(tmp_path):
    categories,tags,patterns=_workspace(tmp_path)
    anchor=tags.find("blue eyes")
    explicit=tags.find("black hair")
    member=tags.add_known_tag("green eyes",category="eyes")
    child=categories.add("Iris details",parent_id="eyes")
    descendant=tags.add_known_tag("violet iris",category=child.id)
    categories.update(
        "eyes",name="Eyes",parent_id="appearance",color_policy="parent_lighter",
        base_tag_id=anchor.id,base_tag_policy="own",
    )
    _write_relationships(
        categories.default_path.with_name("relationships.json"),
        KnowledgeRelationship(
            "default.member.parent",SPECIFICITY,
            (RelationshipEndpoint("tag",member.id,member.display),RelationshipEndpoint("tag",explicit.id,explicit.display)),
            source="default",layer="default",
        ),
        KnowledgeRelationship(
            "default.descendant.parents",SPECIFICITY,
            (
                RelationshipEndpoint("tag",descendant.id,descendant.display),
                RelationshipEndpoint("tag",explicit.id,explicit.display),
                RelationshipEndpoint("tag",anchor.id,anchor.display),
            ),
            source="default",layer="default",
        ),
    )
    _write_relationships(tmp_path/"relationships.json",future_relationship_field={"keep":True})
    session=CategoryWorkspaceSession(tags,categories,patterns)

    direct=session.preview_member_broader_tag_reset("eyes")
    assert member.id in direct.reset_tag_ids and descendant.id not in direct.reset_tag_ids
    assert next(row for row in direct.rows if row.tag_id==anchor.id).status=="no_override"
    expanded=session.preview_member_broader_tag_reset("eyes",include_descendants=True)
    row=next(item for item in expanded.rows if item.tag_id==descendant.id)
    assert row.scope=="descendant" and row.status=="ambiguous"
    assert set(row.target_ids)=={explicit.id,anchor.id}

    session.reset_member_broader_tag_overrides(expanded)
    session.save()
    payload=json.loads((tmp_path/"relationships.json").read_text(encoding="utf-8"))
    assert payload["future_relationship_field"]=={"keep":True}
    effective={item.id:item for item in RelationshipStore(tmp_path/"relationships.json").relationships.values()}
    assert effective["default.member.parent"].disabled
    assert effective["default.descendant.parents"].disabled


def test_member_broader_tag_reset_holds_missing_targets_and_clears_complete_cycles(tmp_path):
    categories,tags,patterns=_workspace(tmp_path)
    first=tags.add_known_tag("green eyes",category="eyes")
    second=tags.add_known_tag("red eyes",category="eyes")
    missing=tags.add_known_tag("silver eyes",category="eyes")
    first.parent_id=second.id; second.parent_id=first.id; missing.parent_id="missing-parent-id"; tags.save()
    session=CategoryWorkspaceSession(tags,categories,patterns)

    plan=session.preview_member_broader_tag_reset("eyes")
    rows={row.tag_id:row for row in plan.rows}
    assert rows[first.id].status==rows[second.id].status=="cycle"
    assert rows[missing.id].status=="unavailable" and not rows[missing.id].can_reset
    assert set(plan.reset_tag_ids)=={first.id,second.id}

    session.reset_member_broader_tag_overrides(plan)
    assert session._state.tags[first.id].parent_id is None
    assert session._state.tags[second.id].parent_id is None
    assert session._state.tags[missing.id].parent_id=="missing-parent-id"


def test_member_broader_tag_reset_stale_authority_blocks_every_file_write(tmp_path):
    categories,tags,patterns=_workspace(tmp_path)
    member=tags.add_known_tag("green eyes",category="eyes")
    member.parent_id=tags.find("black hair").id; tags.save()
    session=CategoryWorkspaceSession(tags,categories,patterns)
    plan=session.preview_member_broader_tag_reset("eyes")
    original_tags=tags.path.read_bytes()
    default_path=categories.default_path.with_name("relationships.json")
    _write_relationships(default_path,externally_changed=True)

    session.reset_member_broader_tag_overrides(plan)
    with pytest.raises(RuntimeError,match="changed after this order was opened"):
        session.save()
    assert tags.path.read_bytes()==original_tags
    assert not (tmp_path/"relationships.json").exists()


def test_member_broader_tag_reset_preview_is_bounded_at_twenty_thousand_tags(tmp_path):
    categories,tags,patterns=_workspace(tmp_path)
    explicit=tags.find("black hair")
    for index in range(20_000):
        record=TagRecord(
            f"scale_member_{index:05d}",f"scale member {index:05d}",category="eyes",
        )
        if index%5_000==0:record.parent_id=explicit.id
        tags.tags[record.id]=record
    tags._rebuild_lookup(); tags.save()
    session=CategoryWorkspaceSession(tags,categories,patterns)

    started=time.perf_counter()
    plan=session.preview_member_broader_tag_reset("eyes")
    elapsed=time.perf_counter()-started

    assert len(plan.rows)==20_001
    assert len(plan.reset_tag_ids)==4
    assert elapsed<5.0


def test_unique_exact_category_name_derives_one_non_persisted_base_anchor(tmp_path):
    categories,tags,patterns=_workspace(tmp_path)
    anchor=tags.add_known_tag("eyes",category="eyes")
    member=tags.add_known_tag("green eyes",category="eyes")
    session=CategoryWorkspaceSession(tags,categories,patterns)

    assert session.exact_category_anchor_ids()=={"eyes":anchor.id}
    assert session.effective_base_tag("eyes")==(
        anchor.id,"eyes","inherit",
    )
    assert tags.effective_base_tag(member,session)==(
        anchor.id,"eyes","inherited",
    )
    assert tags.effective_base_tag(anchor,session)==("","eyes","anchor")
    assert tags.effective_base_tag(member,categories)==(
        anchor.id,"eyes","inherited",
    )
    assert tags.effective_base_tag(anchor,categories)==("","eyes","anchor")
    assert session.get("eyes").base_tag_id==""
    assert session.get("eyes").base_tag_policy=="inherit"

    session.update_category(
        "eyes",name="Eye details",parent_id="appearance",
        color_policy="parent_lighter",
    )
    assert set(session._state.actions[-1]["dependency_tag_ids"])=={
        record.id for record in session.all_tags()
        if record.category=="eyes"
    }
    assert session.effective_base_tag("eyes")==('',None,'inherit')

    assert session.undo()

    duplicate=TagRecord("duplicate_eyes"," EYES ",category="eyes")
    tags.tags[duplicate.id]=duplicate
    ambiguous=CategoryWorkspaceSession(tags,categories,patterns)
    assert "eyes" not in ambiguous.exact_category_anchor_ids()
    assert ambiguous.effective_base_tag("eyes")==("",None,"inherit")

    tags.tags.pop(duplicate.id)
    explicit=tags.find("blue eyes")
    session.update_category(
        "eyes",name="Eyes",parent_id="appearance",color_policy="parent_lighter",
        base_tag_id=explicit.id,base_tag_policy="own",
    )
    assert session.effective_base_tag("eyes")==(
        explicit.id,"eyes","own",
    )


def test_protected_semantic_categories_keep_role_placement_while_children_inherit(tmp_path):
    from core.paths import DEFAULTS_DIR

    categories=CategoryRegistry(DEFAULTS_DIR/"categories.json",tmp_path/"categories.json")
    tags=TagDatabase(tmp_path/"tags.json"); tags.save()
    patterns=PatternRegistry(DEFAULTS_DIR/"patterns.json",tmp_path/"patterns.json")
    session=CategoryWorkspaceSession(tags,categories,patterns)

    child=session.create_category("Supporting cast",parent_id="character_identity")
    assert session.effective_semantic_role("copyright_series")=="character_source"
    assert session.effective_semantic_role("character_identity")=="character_identity"
    assert session.effective_semantic_role("character_outfit")=="character_outfit"
    assert session.effective_semantic_role(child.id)=="character_identity"
    assert child.id in session.category_ids_for_role("character_identity")
    assert session.effective_semantic_role("alternate")==""
    assert "alternate" not in session.category_ids_for_role("character_identity")
    assert all(session.get(value).extras.get("protected") for value in (
        "copyright_series", "character_identity", "character_outfit", "alternate",
    ))

    with pytest.raises(ValueError,match="protected system role"):
        session.update_category(
            "character_identity",name="Character Identity",parent_id=None,
        )
    with pytest.raises(ValueError,match="protected system role"):
        session.delete_category("character_identity")
    with pytest.raises(ValueError,match="cannot be merged away"):
        session.merge_categories("appearance",("character_identity",))

    protected=session.get("character_identity")
    updated=session.update_category(
        protected.id,name="Known Characters",parent_id=protected.parent_id,
        description="Safe presentation customization.",
    )
    assert updated.name=="Known Characters"
    assert session.effective_semantic_role(updated.id)=="character_identity"


def test_category_workspace_keeps_editable_descendants_under_protected_parents_and_explains_locked_reusable_values(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication,QDialog,QLabel,QScrollArea
    from core.paths import DEFAULTS_DIR
    from qt_app.category_workspace import CategoryWorkspace

    app=QApplication.instance() or QApplication([])
    categories=CategoryRegistry(DEFAULTS_DIR/"categories.json",tmp_path/"categories.json")
    tags=TagDatabase(tmp_path/"tags.json"); tags.save()
    patterns=PatternRegistry(DEFAULTS_DIR/"patterns.json",tmp_path/"patterns.json")
    workspace=CategoryWorkspace(tags,categories,patterns,defer_sequence=True)
    workspace.show(); app.processEvents()
    try:
        sections=[
            workspace.structure_tree.topLevelItem(index)
            for index in range(workspace.structure_tree.topLevelItemCount())
        ]
        assert [item.text(0) for item in sections]==[
            "Editable categories","Protected system categories",
        ]
        assert all(not item.flags()&Qt.ItemIsSelectable for item in sections)
        pattern_item=_tree_item_for_key(
            workspace.structure_tree,("category","modifier_pattern"),
        )
        pattern_root=pattern_item
        while pattern_root.parent() is not None:pattern_root=pattern_root.parent()
        assert pattern_root.text(0)=="Protected system categories"
        assert pattern_item.text(2)=="Protected"
        print_item=_tree_item_for_key(workspace.structure_tree,("category","print"))
        print_root=print_item
        while print_root.parent() is not None:print_root=print_root.parent()
        assert print_root.text(0)=="Protected system categories"
        assert print_item.parent() is pattern_item
        assert print_item.text(2)=="Default"
        assert "Patterns" in print_item.toolTip(0)
        size_item=_tree_item_for_key(workspace.structure_tree,("category","size"))
        assert size_item.parent().data(0,Qt.UserRole)==("category","modifier")
        workspace.search.setText("Size"); app.processEvents()
        filtered_size=_tree_item_for_key(workspace.structure_tree,("category","size"))
        assert filtered_size.parent().data(0,Qt.UserRole)==("category","modifier")
        workspace.search.clear(); app.processEvents()

        workspace.selected_key=("category","modifier_pattern")
        workspace._show_details(workspace.selected_key); app.processEvents()
        assert workspace.reusable_modifier_family.isChecked()
        assert not workspace.reusable_modifier_family.isEnabled()
        assert workspace.reusable_modifier_family.text()==(
            "Built-in reusable value collection — always enabled"
        )
        assert "protected system category" in workspace.reusable_modifier_family.toolTip()
        assert workspace.reusable_modifier_family.isHidden()
        assert not workspace.reusable_modifier_locked.isHidden()
        assert "Compatibility is reviewed separately" in workspace.reusable_value_summary.text()

        details={}
        def inspect_protected_editor(dialog):
            dialog.show(); app.processEvents()
            details["scroll"]=dialog.findChild(QScrollArea)
            details["labels"]=[label.text() for label in dialog.findChildren(QLabel)]
            assert workspace.category_parent.isHidden()
            assert not workspace.category_parent_value.isHidden()
            assert workspace.category_parent_label.text()=="System location"
            assert "fixed by the Pattern Modifier system role" in workspace.category_parent_value.text()
            assert workspace.category_advanced_group.isHidden()
            assert details["scroll"].horizontalScrollBar().maximum()==0
            return QDialog.Rejected
        monkeypatch.setattr(QDialog,"exec",inspect_protected_editor)
        workspace._focus_category_details(); app.processEvents()
        assert details["scroll"] is not None
        assert "Protected system category • Pattern Modifier" in details["labels"]
        assert workspace.category_fields.parent() is workspace.inspector

        workspace.selected_key=("category","print")
        workspace._show_details(workspace.selected_key); app.processEvents()
        assert workspace.reusable_modifier_family.isEnabled()
        assert not workspace.reusable_modifier_family.isHidden()
        assert workspace.reusable_modifier_locked.isHidden()
        assert workspace.reusable_modifier_family.text()==(
            "Use this category as a reusable value collection"
        )
    finally:
        workspace.close(); app.processEvents()


def test_category_base_candidate_editor_confirms_exact_plan_before_autosave(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication,QDialog,QMessageBox,QPushButton
    from qt_app.category_workspace import CategoryWorkspace

    class ImmediatePool:
        @staticmethod
        def start(task):task.run()

    app=QApplication.instance() or QApplication([])
    categories,tags,patterns=_workspace(tmp_path)
    anchor=tags.add_known_tag("Eyes",category="eyes"); tags.save()
    workspace=CategoryWorkspace(
        tags,categories,patterns,defer_sequence=True,pool=ImmediatePool(),
    )
    workspace.show(); app.processEvents()
    confirmations=[]
    monkeypatch.setattr(
        QMessageBox,"question",
        lambda _parent,title,message,*_args:(
            confirmations.append((title,message)) or QMessageBox.Yes
        ),
    )
    scope={
        "origin":"category_base_discovery","category_id":"eyes",
        "target_id":anchor.id,"target":anchor.display,
        "match_basis":"stable_id",
        "evidence_label":"Stable ID equals Category ID",
        "before":"Derived fallback","after":"Canonical authority",
        "affected_direct_member_count":1,"descendant_category_count":0,
        "tag_specific_base_override_count":0,
    }
    workspace.selected_key=("category","eyes")
    workspace._show_details(workspace.selected_key)
    workspace.set_category_base_review_context(scope)
    def inspect_editor(dialog):
        dialog.show(); app.processEvents()
        assert not workspace.category_advanced_group.isHidden()
        button=next(
            item for item in dialog.findChildren(QPushButton)
            if item.text()=="Apply Proposed Base Tag…"
        )
        assert button.isEnabled()
        assert button.accessibleDescription()
        assert workspace.category_base_tag.values()==()
        button.click(); app.processEvents()
        assert button.text()=="Applied"
        return QDialog.Rejected
    monkeypatch.setattr(QDialog,"exec",inspect_editor)
    try:
        workspace._focus_category_details(); app.processEvents()
        assert confirmations and confirmations[0][0]==(
            "Apply Reviewed Category Base Candidate"
        )
        assert "0 descendant Categories" in confirmations[0][1]
        assert "Direct members only" in confirmations[0][1]
        assert "Image Knowledge" in confirmations[0][1]
        direct=workspace.session.direct_category_base("eyes")
        assert direct is not None and direct.policy=="own"
        assert direct.base_tag_id==anchor.id
        assert RelationshipStore(tmp_path/"relationships.json").relationships
    finally:
        workspace.close(); app.processEvents()


def test_held_category_base_editor_selects_descendant_scope_and_confirms_impact(
    monkeypatch,tmp_path,
):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import (
        QApplication,QComboBox,QDialog,QLabel,QMessageBox,QPushButton,QScrollArea,
    )
    from qt_app.category_workspace import CategoryWorkspace

    class ImmediatePool:
        @staticmethod
        def start(task):task.run()

    app=QApplication.instance() or QApplication([])
    categories,tags,patterns=_workspace(tmp_path)
    anchor=tags.add_known_tag("Appearance",category="appearance"); tags.save()
    workspace=CategoryWorkspace(
        tags,categories,patterns,defer_sequence=True,pool=ImmediatePool(),
    )
    workspace.show(); app.processEvents()
    confirmations=[]
    monkeypatch.setattr(
        QMessageBox,"question",
        lambda _parent,title,message,*_args:(
            confirmations.append((title,message)) or QMessageBox.Yes
        ),
    )
    scope={
        "origin":"category_base_discovery","category_id":"appearance",
        "target_id":anchor.id,"target":anchor.display,
        "match_basis":"stable_id","evidence_label":"Stable ID equals Category ID",
        "before":"Derived fallback","after":"Canonical authority",
        "direct_member_count":1,"affected_direct_member_count":0,
        "descendant_category_count":2,"descendant_member_count":2,
        "tag_specific_base_override_count":0,
        "independently_safe":False,"effective_target_unchanged":True,
    }
    workspace.selected_key=("category","appearance")
    workspace._show_details(workspace.selected_key)
    workspace.set_category_base_review_context(scope)

    def inspect_editor(dialog):
        dialog.show(); app.processEvents()
        assert not workspace.category_advanced_group.isHidden()
        scope_picker=next(
            item for item in dialog.findChildren(QComboBox)
            if item.accessibleName()=="Category Base candidate member scope"
        )
        proposal=next(
            item for item in dialog.findChildren(QLabel)
            if item.accessibleName()=="Category Base discovery candidate"
        )
        button=next(
            item for item in dialog.findChildren(QPushButton)
            if item.text()=="Apply Proposed Base Tag…"
        )
        editor_scroll=next(
            item for item in dialog.findChildren(QScrollArea)
            if item.accessibleName()=="Edit Category sections"
        )
        assert scope_picker.count()==2
        assert editor_scroll.horizontalScrollBar().maximum()==0
        assert button.mapTo(dialog,button.rect().bottomLeft()).y()<=dialog.height()
        assert "2 branch SDXL Tags change" in proposal.text()
        scope_picker.setCurrentIndex(scope_picker.findData("descendants"))
        app.processEvents()
        assert "Direct and descendant members" in proposal.text()
        assert "0 branch SDXL Tags change" in proposal.text()
        button.click(); app.processEvents()
        assert button.text()=="Applied"
        return QDialog.Rejected

    monkeypatch.setattr(QDialog,"exec",inspect_editor)
    try:
        workspace._focus_category_details(); app.processEvents()
        assert confirmations
        assert "Direct and descendant members" in confirmations[0][1]
        assert "0 branch SDXL Tags change" in confirmations[0][1]
        direct=workspace.session.direct_category_base("appearance")
        assert direct is not None and direct.member_scope=="descendants"
        relationship=next(iter(
            RelationshipStore(tmp_path/"relationships.json").relationships.values()
        ))
        assert dict(relationship.details)["member_scope"]=="descendants"
    finally:
        workspace.close(); app.processEvents()


def test_protected_default_roles_repair_legacy_local_moves_and_tombstones(tmp_path):
    from core.paths import DEFAULTS_DIR

    user_path=tmp_path/"categories.json"
    user_path.write_text(json.dumps({
        "schema_version":4,
        "disabled_default_ids":["character_identity","alternate"],
        "categories":[{
            "id":"character_identity",
            "name":"My Characters",
            "parent_id":"image",
            "description":"Keep this local presentation.",
        }],
    }),encoding="utf-8")

    categories=CategoryRegistry(DEFAULTS_DIR/"categories.json",user_path)
    record=categories.get("character_identity")
    assert record is not None
    assert record.name=="My Characters"
    assert record.description=="Keep this local presentation."
    assert record.parent_id=="copyright_series"
    assert categories.effective_semantic_role(record.id)=="character_identity"
    assert record.id not in categories.disabled_default_ids

    alternate=categories.get("alternate")
    assert alternate is not None and alternate.parent_id=="character_identity"
    assert categories.effective_semantic_role(alternate.id)==""
    assert alternate.id not in categories.category_ids_for_role("character_identity")


def test_lexical_category_inference_excludes_inherited_character_roles(tmp_path):
    defaults=tmp_path/"defaults"; defaults.mkdir()
    defaults.joinpath("categories.json").write_text(json.dumps({
        "schema_version":4,
        "categories":[
            {"id":"character_identity","name":"Character Identity","semantic_role":"character_identity","protected":True},
            {"id":"supporting_cast","name":"Supporting Cast","parent_id":"character_identity"},
            {"id":"ordinary_traits","name":"Ordinary Traits"},
        ],
    }),encoding="utf-8")
    defaults.joinpath("patterns.json").write_text(json.dumps({
        "schema_version":1,"patterns":[],
    }),encoding="utf-8")
    categories=CategoryRegistry(defaults/"categories.json",tmp_path/"categories.json")
    tags=TagDatabase(tmp_path/"tags.json"); tags.apply_category_ordering(categories)
    for display in ("alpha omega","beta omega","gamma omega","delta omega"):
        tags.add_known_tag(display,category="supporting_cast")
    for display in ("alpha lattice","beta lattice","gamma lattice","delta lattice"):
        tags.add_known_tag(display,category="ordinary_traits")
    tags.save()
    foundation=FoundationKnowledge(
        tmp_path/"missing_modifiers.json",tmp_path/"missing_concepts.json",
    )
    suggestions=SuggestionEngine(
        foundation,
        PatternRegistry(defaults/"patterns.json",tmp_path/"patterns.json"),
        tags,
    )

    character_shaped=suggestions.suggest("new omega",include_similar=False)
    ordinary=suggestions.suggest("new lattice",include_similar=False)

    assert categories.effective_semantic_role("supporting_cast")=="character_identity"
    assert character_shaped.category=="uncategorized"
    assert not character_shaped.pattern_id
    assert ordinary.category=="ordinary_traits"
    assert ordinary.pattern_id=="known-family:lattice:ordinary_traits"


def test_default_sync_applies_reviewed_role_move_without_deleting_legacy_local_record(tmp_path):
    from core.default_sync import sync_promoted_defaults

    defaults=tmp_path/"defaults"; user=tmp_path/"user"
    defaults.mkdir(); user.mkdir()
    defaults.joinpath("community_tags.json").write_text(json.dumps({
        "schema_version":5,
        "tags":[{"id":"hero_variant","display":"Hero (traveling outfit)","category":"character_identity"}],
    }),encoding="utf-8")
    defaults.joinpath("characters.json").write_text(json.dumps({
        "schema_version":4,
        "characters":[
            {"id":"hero","name":"Hero","series_id":"work"},
            {"id":"hero_variant","name":"Hero (traveling outfit)","series_id":"work"},
        ],
    }),encoding="utf-8")
    defaults.joinpath("outfits.json").write_text(json.dumps({
        "schema_version":3,"outfits":[],
    }),encoding="utf-8")

    sync_promoted_defaults(defaults,user)

    defaults.joinpath("community_tags.json").write_text(json.dumps({
        "schema_version":6,
        "tags":[{"id":"hero_variant","display":"Hero (traveling outfit)","category":"character_outfit"}],
    }),encoding="utf-8")
    defaults.joinpath("characters.json").write_text(json.dumps({
        "schema_version":5,
        "characters":[{"id":"hero","name":"Hero","series_id":"work"}],
    }),encoding="utf-8")
    defaults.joinpath("outfits.json").write_text(json.dumps({
        "schema_version":3,
        "outfits":[{
            "id":"hero_variant","name":"Hero (traveling outfit)",
            "series_id":"work","character_ids":["hero"],
        }],
    }),encoding="utf-8")

    counts=sync_promoted_defaults(defaults,user)
    saved_tags=json.loads(user.joinpath("tags.json").read_text(encoding="utf-8"))
    saved_characters=json.loads(user.joinpath("characters.json").read_text(encoding="utf-8"))
    saved_outfits=json.loads(user.joinpath("outfits.json").read_text(encoding="utf-8"))

    assert counts["tags_updated"]==1 and counts["outfits"]==1
    assert saved_tags["schema_version"]==TagDatabase.SCHEMA_VERSION
    assert saved_tags["tags"][0]["category"]=="character_outfit"
    assert saved_characters["schema_version"]==CharacterDatabase.CHARACTERS_SCHEMA_VERSION
    assert {item["id"] for item in saved_characters["characters"]}=={"hero","hero_variant"}
    assert saved_outfits["schema_version"]==CharacterDatabase.OUTFITS_SCHEMA_VERSION
    assert [item["id"] for item in saved_outfits["outfits"]]==["hero_variant"]


def test_inherited_base_cycle_resolves_to_review_instead_of_recursing(tmp_path):
    categories,tags,patterns=_workspace(tmp_path); anchor=tags.find("blue eyes"); member=tags.find("black hair")
    categories.update(
        "appearance",name="Appearance",parent_id=None,color=categories.get("appearance").color,
        color_policy=categories.get("appearance").color_policy,base_tag_id=anchor.id,base_tag_policy="own",
    )
    anchor.parent_id=member.id
    assert tags.effective_base_tag(member,categories)==("","appearance","cycle")


def test_removing_a_category_base_tag_restores_safe_inherited_behavior(tmp_path):
    categories,tags,patterns=_workspace(tmp_path); removed=tags.find("blue eyes")
    session=CategoryWorkspaceSession(tags,categories,patterns)
    category=session.update_category(
        "eyes",name="Eyes",parent_id="appearance",color_policy="parent_lighter",
        base_tag_id=removed.id,base_tag_policy="own",
    )
    impact=session.preview_tag_removal((removed.id,))
    assert impact.category_base_refs==(category.id,)
    session.remove_tags((removed.id,))
    assert session.get("eyes").base_tag_id==""
    assert session.get("eyes").base_tag_policy=="inherit"
    assert not any(issue.code=="missing_category_base_tag" for issue in session.structural_issue_records())


def test_structure_edits_share_one_undoable_transaction(tmp_path):
    categories,tags,patterns=_workspace(tmp_path)
    original_categories=categories.user_path.read_bytes() if categories.user_path.exists() else None
    original_tags=tags.path.read_bytes()
    session=CategoryWorkspaceSession(tags,categories,patterns)

    detail=session.create_category("Facial details",parent_id="appearance",color_policy="parent")
    session.change_tag_categories((tags.find("blue eyes").id,),detail.id)
    assert session.has_changes and session.direct_tag_count(detail.id)==1
    assert (categories.user_path.read_bytes() if categories.user_path.exists() else None)==original_categories
    assert tags.path.read_bytes()==original_tags
    assert session.undo() and session.direct_tag_count(detail.id)==0
    assert session.redo() and session.direct_tag_count(detail.id)==1

    result=session.save()
    restored_categories=CategoryRegistry(categories.default_path,categories.user_path)
    restored_tags=TagDatabase(tags.path)
    assert restored_categories.get(detail.id).parent_id=="appearance"
    assert restored_tags.find("blue eyes").category==detail.id
    assert result.backup_directory.joinpath("recovery.json").is_file()


def test_any_category_can_be_designated_as_a_reusable_modifier_family(tmp_path):
    categories,tags,patterns=_workspace(tmp_path)
    session=CategoryWorkspaceSession(tags,categories,patterns)
    animals=session.create_category("Animals",parent_id="appearance")
    session.save()
    animal=tags.add_known_tag("striped animal",category=animals.id)
    tags.save()
    session=CategoryWorkspaceSession(tags,categories,patterns)
    animals=session.get(animals.id)

    updated=session.update_category(
        animals.id,
        name=animals.name,
        parent_id=animals.parent_id,
        color_policy=animals.color_policy,
        reusable_modifier_family=True,
    )
    assert updated.extras["reusable_modifier_family"] is True
    assert session.is_reusable_modifier_family(animals.id)
    assert animals.id in session.reusable_modifier_family_ids()
    assert session._state.actions[-1]["dependency_tag_ids"]==[animal.id]
    session.save()

    restored=CategoryRegistry(categories.default_path,categories.user_path)
    assert restored.get(animals.id).extras["reusable_modifier_family"] is True
    assert restored.is_reusable_modifier_family(animals.id)


def test_tag_removal_is_exact_undoable_and_cleans_stable_relationships(tmp_path):
    categories,tags,patterns=_workspace(tmp_path)
    removed=tags.find("blue eyes"); parent_user=tags.find("black hair")
    implied_user=tags.add_known_tag("green eyes",category="eyes")
    conflict_user=tags.add_known_tag("red eyes",category="eyes")
    parent_user.parent_id=removed.id; implied_user.implies=[removed.id]; conflict_user.conflicts=[removed.id]
    tags.save(); original=tags.path.read_bytes(); session=CategoryWorkspaceSession(tags,categories,patterns)

    preview=session.preview_tag_removal((removed.id,))
    assert (preview.parent_links,preview.implication_links,preview.conflict_links)==(1,1,1)
    assert set(preview.relationship_record_ids)=={parent_user.id,implied_user.id,conflict_user.id}
    session.remove_tags((removed.id,))
    assert removed.id not in session._state.tags and removed.id in session._state.removed_tag_ids
    assert session._state.tags[parent_user.id].parent_id is None
    assert session._state.tags[implied_user.id].implies==[]
    assert session._state.tags[conflict_user.id].conflicts==[]
    assert tags.path.read_bytes()==original
    assert session.impact().removed_tags==(removed.id,)

    assert session.undo() and removed.id in session._state.tags and removed.id not in session._state.removed_tag_ids
    assert session.redo() and removed.id not in session._state.tags
    session.save(); restored=TagDatabase(tags.path)
    assert removed.id not in restored.tags and removed.id in restored.removed_tag_ids
    assert restored.tags[parent_user.id].parent_id is None
    assert restored.tags[implied_user.id].implies==[] and restored.tags[conflict_user.id].conflicts==[]


def test_tag_removal_counts_canonical_semantics_and_cleans_stale_projection(tmp_path):
    categories,tags,patterns=_workspace(tmp_path)
    removed=tags.find("blue eyes"); active_source=tags.find("black hair")
    stale_source=tags.add_known_tag("green eyes",category="eyes")
    stale_source.parent_id=removed.id
    tags.save()
    active=KnowledgeRelationship(
        id="specificity.active_removal",kind=SPECIFICITY,directed=True,
        endpoints=(
            RelationshipEndpoint("tag",active_source.id,active_source.display),
            RelationshipEndpoint("tag",removed.id,removed.display),
        ),layer="user",
    )
    disabled=KnowledgeRelationship(
        id="specificity.disabled_stale",kind=SPECIFICITY,directed=True,
        endpoints=(
            RelationshipEndpoint("tag",stale_source.id,stale_source.display),
            RelationshipEndpoint("tag",removed.id,removed.display),
        ),layer="user",disabled=True,
    )
    _write_relationships(tmp_path/"relationships.json",active,disabled)

    session=CategoryWorkspaceSession(tags,categories,patterns)
    preview=session.preview_tag_removal((removed.id,))

    assert preview.parent_links==1
    assert preview.relationship_record_ids==(active_source.id,)
    assert session._state.tags[stale_source.id].parent_id is None
    assert set(preview.canonical_relationship_ids)=={active.id,disabled.id}
    assert preview.retired_relationship_ids==(active.id,)

    session.remove_tags((removed.id,))
    assert session._state.tags[active_source.id].parent_id is None
    assert session._state.tags[stale_source.id].parent_id is None
    assert session._state.relationships[active.id].disabled
    assert session._state.relationships[disabled.id].disabled


def test_tag_removal_updates_canonical_constraint_and_archived_compatibility(tmp_path):
    categories,tags,patterns=_workspace(tmp_path)
    removed=tags.find("blue eyes"); black=tags.find("black hair")
    green=tags.add_known_tag("green eyes",category="eyes")
    for first,second in ((removed,black),(removed,green),(black,green)):
        first.conflicts.append(second.id); second.conflicts.append(first.id)
    tags.save()
    default_path=categories.default_path.with_name("relationships.json")
    relationship=KnowledgeRelationship(
        id="constraint.eye_palette",
        kind=SCOPED_CONSTRAINT,
        endpoints=tuple(
            RelationshipEndpoint("tag",record.id,record.display)
            for record in (removed,black,green)
        ),
        directed=False,
        label="Eye palette",
        source="reviewed_default",
        layer="default",
        details=(("compatibility_projection","tag.relations.conflicts"),),
        extras={"future_relationship_field":{"keep":True}},
    )
    _write_relationships(default_path,relationship, future_store_field={"keep":True})
    _write_relationships(tmp_path/"relationships.json", future_store_field={"keep":True})
    default_bytes=default_path.read_bytes()

    session=CategoryWorkspaceSession(tags,categories,patterns)
    preview=session.preview_tag_removal((removed.id,))
    assert preview.canonical_relationship_ids==(relationship.id,)
    assert preview.retired_relationship_ids==()
    session.remove_tags((removed.id,))
    candidate=session._state.relationships[relationship.id]
    assert [(item.kind,item.id) for item in candidate.endpoints]==[
        ("tag",black.id),("tag",green.id),
    ]
    assert not candidate.disabled and candidate.layer=="user"
    assert session._state.tags[black.id].conflicts==[]
    assert session._state.tags[green.id].conflicts==[]
    archive=next(iter(session._state.removed_tag_archives.values()))
    archived_removed=archive.tag_record(removed.id)
    assert archived_removed is not None
    assert set(archived_removed.conflicts)=={black.id,green.id}
    session.save()

    assert default_path.read_bytes()==default_bytes
    saved=RelationshipStore(tmp_path/"relationships.json")
    restored=saved.relationships[relationship.id]
    assert not restored.disabled
    assert [(item.kind,item.id) for item in restored.endpoints]==[
        ("tag",black.id),("tag",green.id),
    ]
    assert restored.extras["future_relationship_field"]=={"keep":True}
    assert restored.extras["tag_removal"]["previous_endpoints"][0]["id"]==removed.id
    assert saved.extras["future_store_field"]=={"keep":True}
    stored_tags=json.loads(tags.path.read_text(encoding="utf-8"))
    stored_by_id={item["id"]:item for item in stored_tags["tags"]}
    assert "conflicts" not in stored_by_id[black.id]["relations"]
    assert "conflicts" not in stored_by_id[green.id]["relations"]


def test_removed_tag_archive_round_trip_restores_complete_lifecycle_transaction(tmp_path):
    categories,tags,patterns=_workspace(tmp_path)
    removed=tags.find("blue eyes"); related=tags.find("black hair")
    removed.aliases=["azure eyes"]
    removed.notes="Reviewed blue-eye meaning"
    removed.extras["future_tag_field"]={"keep":True}
    related.parent_id=removed.id
    categories.update(
        "eyes",name="Eyes",parent_id="appearance",
        description=categories.get("eyes").description,
        color=categories.get("eyes").color,
        color_policy=categories.get("eyes").color_policy,
        base_tag_id=removed.id,base_tag_policy="own",
    )
    tags.save()
    default_path=categories.default_path.with_name("relationships.json")
    relationship=KnowledgeRelationship(
        id="entailment.blue_eyes",kind=ENTAILMENT,directed=True,
        endpoints=(
            RelationshipEndpoint("tag",related.id,related.display),
            RelationshipEndpoint("tag",removed.id,removed.display),
        ),layer="default",extras={"future_relationship_field":{"keep":True}},
    )
    _write_relationships(default_path,relationship)
    original_tag=removed.to_dict(); original_related=related.to_dict()
    original_category=categories.get("eyes").to_dict()

    removal=CategoryWorkspaceSession(tags,categories,patterns)
    removal.remove_tags((removed.id,),reason="No longer used in this vocabulary")
    removal.save()

    removed_state=TagDatabase(tags.path)
    assert removed.id in removed_state.removed_tag_ids
    assert removed.id not in removed_state.tags
    assert removed_state.SCHEMA_VERSION==11
    archive=removed_state.removed_archive_for_tag(removed.id)
    assert archive is not None and archive.active
    assert archive.reason=="No longer used in this vocabulary"
    assert archive.tag_record(removed.id).to_dict()==original_tag
    assert archive.related_tags_before[related.id]==original_related
    assert archive.categories_before["eyes"]["record"]==original_category
    assert archive.relationships_before[relationship.id] is None

    restored_categories=CategoryRegistry(categories.default_path,categories.user_path)
    restored_tags=TagDatabase(tags.path); restored_tags.apply_category_ordering(restored_categories)
    restore=CategoryWorkspaceSession(restored_tags,restored_categories,patterns)
    preview=restore.preview_tag_restoration((removed.id,))
    assert preview.restored_tag_ids==(removed.id,)
    assert preview.related_tag_ids==(related.id,)
    assert preview.category_ids==("eyes",)
    assert preview.relationship_ids==(relationship.id,)
    restore.restore_tags((removed.id,),source="removed_vocabulary_review")
    restore.save()

    current=TagDatabase(tags.path)
    restored=current.tags[removed.id]
    assert restored.display=="blue eyes" and restored.aliases==["azure eyes"]
    assert restored.notes=="Reviewed blue-eye meaning"
    assert restored.extras["future_tag_field"]=={"keep":True}
    assert restored.provenance[-1]["action"]=="restore_removed_system_knowledge"
    assert current.tags[related.id].parent_id==removed.id
    assert CategoryRegistry(categories.default_path,categories.user_path).get("eyes").base_tag_id==removed.id
    assert not (tmp_path/"relationships.json").exists()
    restored_archive=current.removed_archive_for_tag(removed.id)
    assert restored_archive is None
    history=next(iter(current.removed_tag_archives.values()))
    assert history.restored_at and history.restored_by=="removed_vocabulary_review"


def test_removed_tag_restore_fails_closed_after_related_record_drift(tmp_path):
    categories,tags,patterns=_workspace(tmp_path)
    removed=tags.find("blue eyes"); related=tags.find("black hair")
    related.parent_id=removed.id; tags.save()
    removal=CategoryWorkspaceSession(tags,categories,patterns)
    removal.remove_tags((removed.id,)); removal.save()
    changed=TagDatabase(tags.path)
    changed.tags[related.id].notes="Reviewed after removal"
    changed.save()
    fresh_categories=CategoryRegistry(categories.default_path,categories.user_path)
    changed.apply_category_ordering(fresh_categories)
    restore=CategoryWorkspaceSession(changed,fresh_categories,patterns)

    with pytest.raises(ValueError,match="changed after removal"):
        restore.preview_tag_restoration((removed.id,))

    assert removed.id in TagDatabase(tags.path).removed_tag_ids
    assert removed.id not in TagDatabase(tags.path).tags


def test_removed_tag_archive_retires_legacy_modifier_projection_and_restores_authority(
    tmp_path,
):
    categories,tags,patterns=_workspace(tmp_path)
    removed=tags.find("blue eyes"); related=tags.find("black hair")
    related.attributes=[removed.id]
    tags.save()
    relationship=KnowledgeRelationship(
        id=modifier_composition_relationship_id(related.id,"modifier_color"),
        kind=MODIFIER_VALUE,
        directed=True,
        endpoints=(
            RelationshipEndpoint("tag",related.id,related.display),
            RelationshipEndpoint("tag",removed.id,removed.display),
        ),
        layer="user",
        source="reviewed",
        details=(("modifier_dimension_id","modifier_color"),),
    )
    _write_relationships(tmp_path/"relationships.json",relationship)

    removal=CategoryWorkspaceSession(tags,categories,patterns)
    assert removal._state.tags[related.id].attributes==[]
    preview=removal.remove_tags((removed.id,))
    assert preview.relationship_record_ids==()
    assert removal._state.tags[related.id].attributes==[]
    removal.save()

    removed_state=TagDatabase(tags.path)
    archive=removed_state.removed_archive_for_tag(removed.id)
    assert archive is not None
    assert related.id not in archive.related_tags_before
    assert RelationshipStore(tmp_path/"relationships.json").relationships[
        relationship.id
    ].disabled

    restored_categories=CategoryRegistry(categories.default_path,categories.user_path)
    restore=CategoryWorkspaceSession(removed_state,restored_categories,patterns)
    restore.restore_tags((removed.id,))
    restore.save()

    restored_payload=json.loads(tags.path.read_text(encoding="utf-8"))
    restored_related=next(
        item for item in restored_payload["tags"] if item["id"]==related.id
    )
    assert "attributes" not in restored_related["relations"]
    restored_relationship=RelationshipStore(
        tmp_path/"relationships.json"
    ).relationships[relationship.id]
    assert not restored_relationship.disabled


def test_removed_tag_restore_rolls_back_every_file_on_write_failure(
    tmp_path,monkeypatch,
):
    categories,tags,patterns=_workspace(tmp_path)
    removed=tags.find("blue eyes")
    categories.update(
        "eyes",name="Eyes",parent_id="appearance",
        description=categories.get("eyes").description,
        color=categories.get("eyes").color,
        color_policy=categories.get("eyes").color_policy,
        base_tag_id=removed.id,base_tag_policy="own",
    )
    removal=CategoryWorkspaceSession(tags,categories,patterns)
    removal.remove_tags((removed.id,)); removal.save()
    before={
        path:(path.read_bytes() if path.exists() else None)
        for path in (tags.path,categories.user_path,tmp_path/"relationships.json")
    }
    current_categories=CategoryRegistry(categories.default_path,categories.user_path)
    current=TagDatabase(tags.path); current.apply_category_ordering(current_categories)
    restore=CategoryWorkspaceSession(current,current_categories,patterns)
    restore.restore_tags((removed.id,))
    monkeypatch.setattr(
        current,"save",
        lambda:(_ for _ in ()).throw(OSError("forced restore failure")),
    )

    with pytest.raises(OSError,match="forced restore failure"):
        restore.save()

    assert {
        path:(path.read_bytes() if path.exists() else None)
        for path in before
    }==before
    reloaded=TagDatabase(tags.path)
    assert removed.id in reloaded.removed_tag_ids
    assert reloaded.removed_archive_for_tag(removed.id) is not None


def test_removed_shipped_tag_restores_the_current_default_and_guards_it(tmp_path):
    from core.default_sync import shipped_tag_record

    root=tmp_path/"app"; defaults=root/"data"/"defaults"; user=root/"data"/"user"
    defaults.mkdir(parents=True); user.mkdir(parents=True)
    defaults.joinpath("categories.json").write_text(json.dumps({
        "schema_version":5,
        "categories":[{"id":"uncategorized","name":"Uncategorized"}],
    }),encoding="utf-8")
    defaults.joinpath("community_tags.json").write_text(json.dumps({
        "schema_version":1,"tags":[{
            "id":"shipped_identity","display":"shipped identity",
            "category":"uncategorized","notes":"Original shipped review",
        }],
    }),encoding="utf-8")
    defaults.joinpath("relationships.json").write_text(json.dumps({
        "schema_version":1,"relationships":[],
    }),encoding="utf-8")
    categories=CategoryRegistry(defaults/"categories.json",user/"categories.json")
    tags=TagDatabase(user/"tags.json"); tags.apply_category_ordering(categories)
    shipped=shipped_tag_record(defaults,"shipped_identity")
    assert shipped is not None
    tags.tags[shipped.id]=shipped; tags._rebuild_lookup(); tags.save()
    removal=CategoryWorkspaceSession(tags,categories)
    removal.remove_tags((shipped.id,)); removal.save()
    archived=TagDatabase(tags.path).removed_archive_for_tag(shipped.id)
    assert archived.recovery_kinds[shipped.id]=="current_default"
    defaults.joinpath("community_tags.json").write_text(json.dumps({
        "schema_version":2,"tags":[{
            "id":"shipped_identity","display":"current shipped identity",
            "aliases":["shipped identity"],"category":"uncategorized",
            "notes":"Current shipped review",
        }],
    }),encoding="utf-8")
    current=TagDatabase(tags.path); current.apply_category_ordering(categories)
    restore=CategoryWorkspaceSession(current,categories)
    restore.restore_tags((shipped.id,))
    restore.save()

    restored=TagDatabase(tags.path).tags[shipped.id]
    assert restored.display=="current shipped identity"
    assert restored.aliases==["shipped identity"]
    assert restored.notes=="Current shipped review"

    second_removal=CategoryWorkspaceSession(TagDatabase(tags.path),categories)
    second_removal.remove_tags((shipped.id,)); second_removal.save()
    current=TagDatabase(tags.path); current.apply_category_ordering(categories)
    stale=CategoryWorkspaceSession(current,categories)
    stale.restore_tags((shipped.id,))
    defaults.joinpath("community_tags.json").write_text(json.dumps({
        "schema_version":3,"tags":[{
            "id":"shipped_identity","display":"changed after preview",
            "category":"uncategorized",
        }],
    }),encoding="utf-8")
    with pytest.raises(RuntimeError,match="changed after this order was opened"):
        stale.save()


def test_tag_removal_persisted_undo_restores_exact_relationship_file_existence(tmp_path):
    categories,tags,patterns=_workspace(tmp_path); removed=tags.find("blue eyes")
    default_path=categories.default_path.with_name("relationships.json")
    relationship=KnowledgeRelationship(
        id="alias.blue_eyes",
        kind=IDENTITY_ALIAS,
        endpoints=(
            RelationshipEndpoint("alias_text","azure eyes","Azure eyes"),
            RelationshipEndpoint("tag",removed.id,removed.display),
        ),
        directed=True,
        source="reviewed_default",
        layer="default",
    )
    _write_relationships(default_path,relationship)
    user_path=tmp_path/"relationships.json"
    assert not user_path.exists()
    session=CategoryWorkspaceSession(tags,categories,patterns)

    preview=session.preview_tag_removal((removed.id,))
    assert preview.retired_relationship_ids==(relationship.id,)
    session.remove_tags((removed.id,))
    session.save(preserve_history=True)
    tombstone=RelationshipStore(user_path).relationships[relationship.id]
    assert tombstone.disabled
    assert [(item.kind,item.id) for item in tombstone.endpoints]==[
        ("alias_text","azure eyes"),("removed_tag",removed.id),
    ]

    assert session.undo()
    session.save(preserve_history=True)
    assert not user_path.exists()
    assert removed.id in TagDatabase(tags.path).tags


def test_tag_removal_retires_directed_relationship_when_source_is_removed(tmp_path):
    categories,tags,patterns=_workspace(tmp_path); removed=tags.find("blue eyes")
    green=tags.add_known_tag("green eyes",category="eyes"); tags.save()
    relationship=KnowledgeRelationship(
        id="entailment.removed_source",kind=ENTAILMENT,directed=True,
        endpoints=(
            RelationshipEndpoint("tag",removed.id,removed.display),
            RelationshipEndpoint("tag",tags.find("black hair").id,"Black hair"),
            RelationshipEndpoint("tag",green.id,green.display),
        ),layer="default",
    )
    _write_relationships(categories.default_path.with_name("relationships.json"),relationship)
    session=CategoryWorkspaceSession(tags,categories,patterns)

    preview=session.preview_tag_removal((removed.id,))
    assert preview.retired_relationship_ids==(relationship.id,)
    session.remove_tags((removed.id,)); retired=session._state.relationships[relationship.id]
    assert retired.disabled
    assert [(item.kind,item.id) for item in retired.endpoints]==[
        ("removed_tag",removed.id),
        ("tag",tags.find("black hair").id),
        ("tag",green.id),
    ]
    assert retired.extras["tag_removal"]["action"]=="retired_removed_source"


def test_tag_removal_blocks_canonical_overlap_with_different_reviewed_details(tmp_path):
    categories,tags,patterns=_workspace(tmp_path)
    removed=tags.find("blue eyes"); black=tags.find("black hair")
    green=tags.add_known_tag("green eyes",category="eyes"); tags.save()
    path=categories.default_path.with_name("relationships.json")
    changing=KnowledgeRelationship(
        id="constraint.changing",kind=SCOPED_CONSTRAINT,directed=False,
        endpoints=tuple(RelationshipEndpoint("tag",item.id,item.display) for item in (removed,black,green)),
        details=(("condition","daylight"),),layer="default",
    )
    existing=KnowledgeRelationship(
        id="constraint.existing",kind=SCOPED_CONSTRAINT,directed=False,
        endpoints=tuple(RelationshipEndpoint("tag",item.id,item.display) for item in (black,green)),
        details=(("condition","night"),),layer="default",
    )
    _write_relationships(path,changing,existing)
    originals=(tags.path.read_bytes(),path.read_bytes())
    session=CategoryWorkspaceSession(tags,categories,patterns)

    with pytest.raises(ValueError,match="different reviewed details or conditions"):
        session.preview_tag_removal((removed.id,))
    assert not session.has_changes
    assert (tags.path.read_bytes(),path.read_bytes())==originals
    assert not (tmp_path/"relationships.json").exists()


def test_tag_removal_retires_exact_duplicate_canonical_remainder(tmp_path):
    categories,tags,patterns=_workspace(tmp_path)
    removed=tags.find("blue eyes"); black=tags.find("black hair")
    green=tags.add_known_tag("green eyes",category="eyes"); tags.save()
    path=categories.default_path.with_name("relationships.json")
    endpoints=tuple(RelationshipEndpoint("tag",item.id,item.display) for item in (black,green))
    changing=KnowledgeRelationship(
        id="constraint.changing",kind=SCOPED_CONSTRAINT,directed=False,
        endpoints=(RelationshipEndpoint("tag",removed.id,removed.display),*endpoints),
        details=(("condition","same owner"),),layer="default",
    )
    existing=KnowledgeRelationship(
        id="constraint.existing",kind=SCOPED_CONSTRAINT,directed=False,
        endpoints=endpoints,details=(("condition","same owner"),),layer="default",
    )
    _write_relationships(path,changing,existing)
    session=CategoryWorkspaceSession(tags,categories,patterns)

    preview=session.preview_tag_removal((removed.id,))
    assert preview.canonical_relationship_ids==(changing.id,existing.id)
    assert preview.retired_relationship_ids==(existing.id,)
    session.remove_tags((removed.id,)); retired=session._state.relationships[existing.id]
    assert retired.disabled
    assert retired.extras["tag_removal"]["superseded_by_relationship_id"]==changing.id
    assert retired.extras["tag_removal"]["previous_endpoints"][0]["id"]==black.id


def test_tag_removal_blocks_reviewed_character_knowledge_references(tmp_path):
    categories,tags,patterns=_workspace(tmp_path); removed=tags.find("blue eyes")
    characters=CharacterDatabase(tmp_path)
    characters.characters["hero"]=CharacterRecord(
        id="hero",name="Hero",
        knowledge_tag={"status":"reviewed","tag_id":removed.id},
        tag_associations=[{"tag":removed.display,"status":"reviewed"}],
    )
    characters.save()
    original=tags.path.read_bytes()
    session=CategoryWorkspaceSession(tags,categories,patterns,characters)

    with pytest.raises(ValueError,match="Character Knowledge Tag links first") as error:
        session.preview_tag_removal((removed.id,))
    assert "Hero" in str(error.value)
    assert not session.has_changes and tags.path.read_bytes()==original
    assert removed.id in session._state.tags


def test_tag_removal_stale_character_knowledge_blocks_every_write(tmp_path):
    categories,tags,patterns=_workspace(tmp_path); removed=tags.find("blue eyes")
    characters=CharacterDatabase(tmp_path)
    original_tags=tags.path.read_bytes()
    session=CategoryWorkspaceSession(tags,categories,patterns,characters)
    session.remove_tags((removed.id,))
    external=CharacterDatabase(tmp_path)
    external.characters["hero"]=CharacterRecord(
        id="hero",name="Hero",
        knowledge_tag={"status":"reviewed","tag_id":removed.id},
    )
    external.save()

    with pytest.raises(RuntimeError,match="changed after this order was opened"):
        session.save()
    assert tags.path.read_bytes()==original_tags
    assert removed.id in TagDatabase(tags.path).tags


def test_tag_removal_stale_default_relationship_blocks_every_write(tmp_path):
    categories,tags,patterns=_workspace(tmp_path); removed=tags.find("blue eyes")
    path=categories.default_path.with_name("relationships.json")
    relationship=KnowledgeRelationship(
        id="constraint.stale",kind=SCOPED_CONSTRAINT,directed=False,
        endpoints=(
            RelationshipEndpoint("tag",removed.id,removed.display),
            RelationshipEndpoint("tag",tags.find("black hair").id,"Black hair"),
        ),layer="default",
    )
    _write_relationships(path,relationship)
    original_tags=tags.path.read_bytes()
    session=CategoryWorkspaceSession(tags,categories,patterns)
    session.remove_tags((removed.id,))
    _write_relationships(path,relationship, externally_changed=True)

    with pytest.raises(RuntimeError,match="changed after this order was opened"):
        session.save()
    assert tags.path.read_bytes()==original_tags
    assert not (tmp_path/"relationships.json").exists()


def test_removed_shipped_tag_tombstone_prevents_default_resync(tmp_path):
    from core.default_sync import sync_promoted_defaults

    defaults=tmp_path/"defaults"; user=tmp_path/"user"; defaults.mkdir(); user.mkdir()
    defaults.joinpath("foundation_tags.json").write_text(json.dumps({
        "schema_version":1,"tags":[
            {"id":"shipped_tag","display":"shipped tag","category":"uncategorized"},
            {"id":"shipped_alias_id","display":"renamed shipped tag","category":"uncategorized"},
        ],
    }),encoding="utf-8")
    user.joinpath("tags.json").write_text(json.dumps({
        "schema_version":5,"tags":[],"merge_rules":[],"removed_tag_ids":["shipped_tag","local_stable_id"],
    }),encoding="utf-8")
    user.joinpath("default_knowledge_state.json").write_text(json.dumps({
        "schema_version":2,"records":{"tags":{"shipped_alias_id":{"local_id":"local_stable_id"}}},
    }),encoding="utf-8")

    sync_promoted_defaults(defaults,user)
    restored=TagDatabase(user/"tags.json")
    assert not restored.tags and restored.removed_tag_ids=={"shipped_tag","local_stable_id"}
    explicit=restored.add_known_tag("shipped tag",category="uncategorized"); restored.save()
    assert explicit.id=="shipped_tag" and TagDatabase(user/"tags.json").removed_tag_ids=={"local_stable_id"}


def test_automatic_membership_save_preserves_persisted_undo_and_redo(tmp_path):
    categories,tags,patterns=_workspace(tmp_path)
    session=CategoryWorkspaceSession(tags,categories,patterns)
    tag_id=tags.find("blue eyes").id

    session.change_tag_categories((tag_id,),"hair")
    session.save(preserve_history=True)
    assert not session.has_changes and session.can_undo
    assert TagDatabase(tags.path).tags[tag_id].category=="hair"

    assert session.undo() and session.last_history_target_was_saved and session.has_changes
    session.save(preserve_history=True)
    assert not session.has_changes and session.can_redo
    assert TagDatabase(tags.path).tags[tag_id].category=="eyes"

    assert session.redo() and session.last_history_target_was_saved and session.has_changes
    session.save(preserve_history=True)
    assert TagDatabase(tags.path).tags[tag_id].category=="hair"


def test_category_details_only_save_preserves_unrelated_knowledge_files(tmp_path):
    categories,tags,patterns=_workspace(tmp_path)
    session=CategoryWorkspaceSession(tags,categories,patterns)
    tag_bytes=tags.path.read_bytes(); tag_mtime=tags.path.stat().st_mtime_ns
    pattern_bytes=patterns.user_path.read_bytes() if patterns.user_path.exists() else None
    record=session.get("eyes")
    session.update_category("eyes",name=record.name,parent_id=record.parent_id,description="Reviewed category",color=record.color,color_policy=record.color_policy)

    session.save(category_details_only=True,preserve_history=True)

    assert TagDatabase(tags.path).find("blue eyes").category=="eyes"
    assert tags.path.read_bytes()==tag_bytes and tags.path.stat().st_mtime_ns==tag_mtime
    assert (patterns.user_path.read_bytes() if patterns.user_path.exists() else None)==pattern_bytes
    assert CategoryRegistry(categories.default_path,categories.user_path).get("eyes").description=="Reviewed category"

    session.change_tag_categories((tags.find("blue eyes").id,),"hair")
    assert session.impact().changed_tags==(tags.find("blue eyes").id,)
    with pytest.raises(ValueError,match="cannot include SDXL Tag"):
        session.save(category_details_only=True,preserve_history=True)
    assert tags.path.read_bytes()==tag_bytes


def test_category_details_save_keeps_canonical_base_projection_free_and_undoable(
    tmp_path,
):
    categories,tags,patterns=_workspace(tmp_path)
    base=tags.find("blue eyes")
    relationship=KnowledgeRelationship(
        id="category-base-eyes",
        kind=CATEGORY_BASE,
        endpoints=(
            RelationshipEndpoint("category","eyes","Eyes"),
            RelationshipEndpoint("tag",base.id,base.display),
        ),
        directed=True,
        scope="organization",
        label="Eyes Category Base Tag",
        reviewed=True,
        source="test",
        details=(("policy","own"),),
        layer="default",
    )
    _write_relationships(
        categories.default_path.with_name("relationships.json"),relationship,
    )
    session=CategoryWorkspaceSession(tags,categories,patterns)
    record=session.get("eyes")

    updated=session.update_category(
        "eyes",name=record.name,parent_id=record.parent_id,
        description=record.description,color="#315A78",color_policy="own",
        base_tag_id=base.id,base_tag_policy="own",
    )

    assert session.direct_category_base("eyes").base_tag_id==base.id
    assert updated.base_tag_id=="" and updated.base_tag_policy=="inherit"
    session.save(category_details_only=True,preserve_history=True)
    assert session.can_undo
    restored=CategoryRegistry(categories.default_path,categories.user_path)
    assert restored.get("eyes").color=="#315A78"


def test_category_save_allows_unchanged_preexisting_health_issues(tmp_path):
    categories,tags,patterns=_workspace(tmp_path)
    dangling=tags.add_known_tag("dangling category tag",category="retired_category")
    tags.save()
    session=CategoryWorkspaceSession(tags,categories,patterns)
    assert any(
        issue.code=="missing_tag_category" and issue.record_keys==(("tag",dangling.id),)
        for issue in session.structural_issue_records()
    )

    created=session.create_category("Rosette Markings",parent_id="appearance")
    session.save(preserve_history=True)

    restored=CategoryRegistry(categories.default_path,categories.user_path)
    assert restored.get(created.id).parent_id=="appearance"
    assert TagDatabase(tags.path).tags[dangling.id].category=="retired_category"


def test_category_save_still_blocks_new_health_issues(tmp_path):
    categories,tags,patterns=_workspace(tmp_path)
    session=CategoryWorkspaceSession(tags,categories,patterns)
    created=session.create_category("Rosette Markings",parent_id="appearance")
    session._state.categories[created.id].parent_id="missing_parent"

    with pytest.raises(ValueError,match="introduced by this change"):
        session.save()


def test_merge_reassigns_children_tags_patterns_and_disables_removed_default(tmp_path):
    categories,tags,patterns=_workspace(tmp_path)
    session=CategoryWorkspaceSession(tags,categories,patterns)
    preview=session.preview_category_merge("hair",("eyes",))
    assert preview.tag_ids==(tags.find("blue eyes").id,)
    assert preview.pattern_ids==("eye_color",)

    session.merge_categories("hair",("eyes",))
    impact=session.impact()
    assert impact.removed_categories==("eyes",)
    assert impact.reassigned_tags==(tags.find("blue eyes").id,)
    assert impact.reassigned_patterns==("eye_color",)
    session.save()

    restored=CategoryRegistry(categories.default_path,categories.user_path)
    restored_patterns=PatternRegistry(patterns.default_path,patterns.user_path)
    assert restored.get("eyes") is None and "eyes" in restored.disabled_default_ids
    assert TagDatabase(tags.path).find("blue eyes").category=="hair"
    assert restored_patterns.patterns["eye_color"].category=="hair"
    assert restored_patterns.patterns["eye_color"].extras["future_pattern_field"]=="keep"


def test_nested_category_delete_promotes_direct_members_preserves_descendants_and_round_trips(tmp_path):
    categories,tags,patterns=_workspace(tmp_path); session=CategoryWorkspaceSession(tags,categories,patterns)
    details=session.create_category("Eye details",parent_id="eyes")
    pupil=session.create_category("Pupil",parent_id=details.id)
    preview=session.preview_category_deletion("eyes")
    assert preview.destination_id=="appearance"
    assert preview.child_categories==(details.id,)
    assert preview.tag_ids==(tags.find("blue eyes").id,)
    assert preview.pattern_ids==("eye_color",)
    assert preview.disables_default

    session.delete_category("eyes")
    assert session.get("eyes") is None and "eyes" in session._state.disabled_default_ids
    assert session.get(details.id).parent_id=="appearance"
    assert session.get(pupil.id).parent_id==details.id
    assert session._state.tags[tags.find("blue eyes").id].category=="appearance"
    assert session._state.patterns["eye_color"].category=="appearance"
    assert session._state.tags[tags.find("blue eyes").id].ordering.group=="subject_traits"
    impact=session.impact()
    assert impact.removed_categories==("eyes",)
    assert impact.reassigned_tags==(tags.find("blue eyes").id,)
    assert impact.reassigned_patterns==("eye_color",)

    assert session.undo() and session.get("eyes") is not None and session.get(details.id).parent_id=="eyes"
    assert session.redo() and session.get("eyes") is None and session.get(details.id).parent_id=="appearance"
    session.save()
    restored_categories=CategoryRegistry(categories.default_path,categories.user_path)
    restored_patterns=PatternRegistry(patterns.default_path,patterns.user_path)
    assert restored_categories.get("eyes") is None and "eyes" in restored_categories.disabled_default_ids
    assert restored_categories.get(details.id).parent_id=="appearance"
    assert restored_categories.get(pupil.id).parent_id==details.id
    assert TagDatabase(tags.path).find("blue eyes").category=="appearance"
    assert restored_patterns.patterns["eye_color"].category=="appearance"


def test_category_delete_requires_safe_destination_and_rejects_protected_or_colliding_structure(tmp_path):
    categories,tags,patterns=_workspace(tmp_path); session=CategoryWorkspaceSession(tags,categories,patterns)
    scene_child=session.create_category("Lighting",parent_id="scene")
    with pytest.raises(ValueError,match="replacement category"):
        session.preview_category_deletion("scene")
    with pytest.raises(ValueError,match="descendants"):
        session.preview_category_deletion("scene",replacement_id=scene_child.id)
    preview=session.preview_category_deletion("scene",replacement_id="appearance")
    assert preview.destination_id=="appearance" and preview.child_categories==(scene_child.id,)

    uncategorized=session.create_category("Uncategorized")
    assert uncategorized.id=="uncategorized"
    with pytest.raises(ValueError,match="cannot be deleted"):
        session.preview_category_deletion(uncategorized.id,replacement_id="appearance")
    with pytest.raises(ValueError,match="no longer available"):
        session.preview_category_deletion("missing",replacement_id="appearance")

    session.create_category("Details",parent_id="eyes")
    session.create_category("Details",parent_id="appearance")
    with pytest.raises(ValueError,match="duplicate child category"):
        session.preview_category_deletion("eyes")


def test_category_delete_save_failure_restores_all_three_knowledge_files(monkeypatch,tmp_path):
    categories,tags,patterns=_workspace(tmp_path)
    originals={
        categories.user_path:categories.user_path.read_bytes() if categories.user_path.exists() else None,
        tags.path:tags.path.read_bytes(),
        patterns.user_path:patterns.user_path.read_bytes() if patterns.user_path.exists() else None,
    }
    session=CategoryWorkspaceSession(tags,categories,patterns); session.delete_category("eyes")

    def fail_pattern_save():
        patterns.user_path.write_text('{"interrupted":true}\n',encoding="utf-8")
        raise RuntimeError("simulated deletion save failure")
    monkeypatch.setattr(patterns,"save_user",fail_pattern_save)

    with pytest.raises(RuntimeError,match="simulated deletion save failure"):
        session.save()
    for path,raw in originals.items():
        assert (path.read_bytes() if path.exists() else None)==raw
    assert categories.get("eyes") is not None
    assert tags.find("blue eyes").category=="eyes"
    assert patterns.patterns["eye_color"].category=="eyes"


def test_three_file_save_failure_restores_categories_tags_and_patterns(monkeypatch,tmp_path):
    categories,tags,patterns=_workspace(tmp_path)
    originals={
        categories.user_path:categories.user_path.read_bytes() if categories.user_path.exists() else None,
        tags.path:tags.path.read_bytes(),
        patterns.user_path:patterns.user_path.read_bytes() if patterns.user_path.exists() else None,
    }
    session=CategoryWorkspaceSession(tags,categories,patterns)
    session.merge_categories("hair",("eyes",))

    def fail_pattern_save():
        patterns.user_path.write_text('{"interrupted":true}\n',encoding="utf-8")
        raise RuntimeError("simulated pattern write failure")
    monkeypatch.setattr(patterns,"save_user",fail_pattern_save)

    with pytest.raises(RuntimeError,match="simulated pattern write failure"):
        session.save()

    for path,raw in originals.items():
        assert (path.read_bytes() if path.exists() else None)==raw
    manifests=sorted((tmp_path/"backups"/"category-workspace").glob("*/recovery.json"))
    assert manifests and json.loads(manifests[-1].read_text(encoding="utf-8"))["status"]=="restored"
    assert categories.get("eyes") is not None
    assert tags.find("blue eyes").category=="eyes"
    assert patterns.patterns["eye_color"].category=="eyes"


def test_tag_removal_relationship_write_failure_restores_all_four_files(monkeypatch,tmp_path):
    import core.tag_order_workspace as workspace_module

    categories,tags,patterns=_workspace(tmp_path); removed=tags.find("blue eyes")
    default_path=categories.default_path.with_name("relationships.json")
    relationship=KnowledgeRelationship(
        id="constraint.rollback",kind=SCOPED_CONSTRAINT,directed=False,
        endpoints=(
            RelationshipEndpoint("tag",removed.id,removed.display),
            RelationshipEndpoint("tag",tags.find("black hair").id,"Black hair"),
        ),layer="default",
    )
    _write_relationships(default_path,relationship)
    user_path=tmp_path/"relationships.json"
    originals={
        categories.user_path:categories.user_path.read_bytes() if categories.user_path.exists() else None,
        tags.path:tags.path.read_bytes(),
        patterns.user_path:patterns.user_path.read_bytes() if patterns.user_path.exists() else None,
        user_path:None,
    }
    session=CategoryWorkspaceSession(tags,categories,patterns)
    session.remove_tags((removed.id,))
    original_atomic=workspace_module._atomic_text
    failed=False

    def fail_relationship_write(path,text):
        nonlocal failed
        original_atomic(path,text)
        if Path(path)==user_path and not failed:
            failed=True
            raise RuntimeError("simulated relationship write failure")

    monkeypatch.setattr(workspace_module,"_atomic_text",fail_relationship_write)
    with pytest.raises(RuntimeError,match="simulated relationship write failure"):
        session.save()

    for path,raw in originals.items():
        assert (path.read_bytes() if path.exists() else None)==raw
    manifests=sorted((tmp_path/"backups"/"category-workspace").glob("*/recovery.json"))
    assert manifests and json.loads(manifests[-1].read_text(encoding="utf-8"))["status"]=="restored"
    assert removed.id in tags.tags


def test_pending_category_workspace_recovery_restores_relationship_file(tmp_path):
    relationship_path=tmp_path/"relationships.json"
    relationship_path.write_text('{"interrupted":true}\n',encoding="utf-8")
    backup=tmp_path/"backups"/"category-workspace"/"interrupted"; backup.mkdir(parents=True)
    original=b'{"schema_version":1,"relationships":[]}\n'
    backup.joinpath("0_relationships.json").write_bytes(original)
    manifest={"status":"pending","files":[{
        "target":str(relationship_path.resolve()),
        "backup":"0_relationships.json",
        "existed":True,
    }]}
    backup.joinpath("recovery.json").write_text(json.dumps(manifest),encoding="utf-8")

    restored=CategoryWorkspaceSession.recover_interrupted(tmp_path)
    assert restored==[backup]
    assert relationship_path.read_bytes()==original
    assert json.loads(backup.joinpath("recovery.json").read_text(encoding="utf-8"))["status"]=="restored"


def test_workspace_save_preserves_unknown_fields_in_every_knowledge_file(tmp_path):
    categories,tags,patterns=_workspace(tmp_path)
    category_payload={
        "schema_version":4,"future_categories_top":{"keep":True},
        "disabled_default_ids":["future_shipped_category"],"categories":[],
    }
    categories.user_path.write_text(json.dumps(category_payload),encoding="utf-8"); categories.load()

    tag_payload=json.loads(tags.path.read_text(encoding="utf-8"))
    blue=next(item for item in tag_payload["tags"] if item["display"]=="blue eyes")
    blue["future_tag"]={"keep":True}; blue["relations"]["future_relation"]="keep"
    blue["ordering"]["future_ordering"]="keep"; blue["content_sensitivity"]["future_sensitivity"]="keep"
    tag_payload["future_tags_top"]=["keep"]
    tag_payload["merge_rules"]=[{
        "id":"future_merge","source_tags":["blue eyes","black hair"],"target_tag":"blue eyes",
        "future_merge_rule":{"keep":True},
    }]
    tags.path.write_text(json.dumps(tag_payload),encoding="utf-8"); tags.load(); tags.apply_category_ordering(categories)

    pattern_payload={
        "schema_version":1,"future_patterns_top":{"keep":True},
        "patterns":[{"id":"eye_color","name":"Eye color","regex":".+ eyes","category":"eyes","future_pattern_field":"keep"}],
    }
    patterns.user_path.write_text(json.dumps(pattern_payload),encoding="utf-8"); patterns.load()

    session=CategoryWorkspaceSession(tags,categories,patterns); session.merge_categories("hair",("eyes",)); session.save()

    saved_categories=json.loads(categories.user_path.read_text(encoding="utf-8"))
    saved_tags=json.loads(tags.path.read_text(encoding="utf-8")); saved_blue=next(item for item in saved_tags["tags"] if item["display"]=="blue eyes")
    saved_patterns=json.loads(patterns.user_path.read_text(encoding="utf-8"))
    assert saved_categories["future_categories_top"]=={"keep":True}
    assert set(saved_categories["disabled_default_ids"])=={"eyes","future_shipped_category"}
    assert saved_tags["future_tags_top"]==["keep"]
    assert saved_blue["future_tag"]=={"keep":True}
    assert saved_blue["relations"]["future_relation"]=="keep"
    assert saved_blue["ordering"]["future_ordering"]=="keep"
    assert saved_blue["content_sensitivity"]["future_sensitivity"]=="keep"
    assert saved_tags["merge_rules"][0]["future_merge_rule"]=={"keep":True}
    assert saved_patterns["future_patterns_top"]=={"keep":True}
    assert saved_patterns["patterns"][0]["future_pattern_field"]=="keep"


def test_structure_rejects_cycles_and_duplicate_siblings(tmp_path):
    categories,tags,patterns=_workspace(tmp_path)
    session=CategoryWorkspaceSession(tags,categories,patterns)
    with pytest.raises(ValueError,match="descendants"):
        session.update_category("appearance",name="Appearance",parent_id="eyes")
    with pytest.raises(ValueError,match="already exists"):
        session.create_category(" Eyes ",parent_id="appearance")


def test_merge_rejects_duplicate_children_arriving_from_different_branches(tmp_path):
    categories,tags,patterns=_workspace(tmp_path); session=CategoryWorkspaceSession(tags,categories,patterns)
    session.create_category("Details",parent_id="eyes"); session.create_category("Details",parent_id="hair")
    with pytest.raises(ValueError,match="duplicate child category"):
        session.merge_categories("appearance",("eyes","hair"))


def test_new_nested_categories_inherit_order_and_a_depth_gradient_by_default(tmp_path):
    categories,tags,patterns=_workspace(tmp_path)
    assert categories.get("eyes").color_policy=="parent_lighter"
    session=CategoryWorkspaceSession(tags,categories,patterns)

    child=session.create_category("Face",parent_id="appearance")
    grandchild=session.create_category("Freckles",parent_id=child.id)

    assert child.color_policy==grandchild.color_policy=="parent_lighter"
    assert child.ordering_group==grandchild.ordering_group==""
    assert session._category_effective(grandchild.id)[:2]==("subject_traits",500)
    child_color,source,child_depth,_=session.effective_color(child.id)
    grandchild_color,grandchild_source,grandchild_depth,_=session.effective_color(grandchild.id)
    assert source==grandchild_source=="appearance"
    assert child_depth==1 and grandchild_depth==2
    assert child_color not in {"",categories.get("appearance").color}
    assert grandchild_color not in {"",child_color}

    top=session.create_category("Facial geometry")
    session.update_category(top.id,name=top.name,parent_id="appearance",color_policy=top.color_policy)
    assert top.color_policy=="parent_lighter"
    assert top.ordering_group=="" and session._category_effective(top.id)[:2]==("subject_traits",500)


def test_category_color_policy_and_tombstones_round_trip_through_knowledge_pack(tmp_path):
    source=tmp_path/"source"; destination=tmp_path/"destination"
    for root in (source,destination):
        (root/"data"/"defaults").mkdir(parents=True)
        (root/"data"/"defaults"/"categories.json").write_text(json.dumps({
            "schema_version":4,
            "categories":[{"id":"appearance","name":"Appearance","color":"#204060"},{"id":"eyes","name":"Eyes","parent_id":"appearance"},{"id":"retired_default","name":"Retired default"}],
        }),encoding="utf-8")
    (source/"data"/"user").mkdir(parents=True)
    (source/"data"/"user"/"categories.json").write_text(json.dumps({
        "schema_version":4,
        "categories":[{"id":"eyes","name":"Eyes","parent_id":"appearance","color_policy":"parent_lighter","future_field":{"keep":True}}],
        "disabled_default_ids":["retired_default"],
    }),encoding="utf-8")

    pack=export_knowledge_pack(source,source/"category-pack.zip")
    plan=plan_knowledge_pack_import(destination,pack)
    assert plan.can_apply, (
        plan.issues,plan.record_decisions,plan.removal_decisions,
    )
    result=import_knowledge_pack(destination,pack,plan=plan)
    payload=json.loads((destination/"data"/"user"/"categories.json").read_text(encoding="utf-8"))

    assert result["categories"]["overridden"]==1
    assert result["categories"]["disabled_defaults"]==1
    assert payload["categories"][0]["color_policy"]=="parent_lighter"
    assert payload["categories"][0]["future_field"]=={"keep":True}
    assert payload["disabled_default_ids"]==["retired_default"]


def test_removed_tag_tombstones_round_trip_through_knowledge_pack(tmp_path):
    source=tmp_path/"source"; destination=tmp_path/"destination"
    for root in (source,destination):
        (root/"data"/"defaults").mkdir(parents=True)
        (root/"data"/"user").mkdir(parents=True)
        (root/"data"/"defaults"/"categories.json").write_text(json.dumps({
            "schema_version":4,"categories":[{"id":"other","name":"Other"}],
        }),encoding="utf-8")
    (source/"data"/"user"/"tags.json").write_text(json.dumps({
        "schema_version":5,
        "tags":[{"id":"canonical_tag","display":"canonical tag","category":"other"}],
        "merge_rules":[],"removed_tag_ids":["retired_tag"],
        "merged_tag_ids":{"duplicate_tag":"canonical_tag"},
    }),encoding="utf-8")

    pack=export_knowledge_pack(source,source/"tag-removal-pack.zip")
    with zipfile.ZipFile(pack) as archive:
        exported=json.loads(archive.read("data/user/tags.json"))
    assert exported["legacy_removed_tag_ids"]==["retired_tag"]
    assert exported["removed_tag_archives"]==[]
    result=import_knowledge_pack(destination,pack)
    payload=json.loads((destination/"data"/"user"/"tags.json").read_text(encoding="utf-8"))

    assert result["tags"]["removed_tags_added"]==1
    assert payload["removed_tag_ids"]==["retired_tag"]
    assert payload["merged_tag_ids"]=={"duplicate_tag":"canonical_tag"}


def test_knowledge_pack_rejects_redirect_that_shadows_a_live_local_tag(tmp_path):
    source=tmp_path/"source"; destination=tmp_path/"destination"
    for root in (source,destination):
        (root/"data"/"defaults").mkdir(parents=True)
        (root/"data"/"user").mkdir(parents=True)
        (root/"data"/"defaults"/"categories.json").write_text(json.dumps({
            "schema_version":4,"categories":[{"id":"other","name":"Other"}],
        }),encoding="utf-8")
    (source/"data"/"user"/"tags.json").write_text(json.dumps({
        "schema_version":5,
        "tags":[{"id":"canonical_tag","display":"canonical tag","category":"other"}],
        "merge_rules":[],
        "removed_tag_ids":["duplicate_tag"],
        "merged_tag_ids":{"duplicate_tag":"canonical_tag"},
    }),encoding="utf-8")
    (destination/"data"/"user"/"tags.json").write_text(json.dumps({
        "schema_version":5,
        "tags":[{"id":"duplicate_tag","display":"different live tag","category":"other"}],
        "merge_rules":[],
    }),encoding="utf-8")

    pack=export_knowledge_pack(source,source/"tag-redirect-pack.zip")
    result=import_knowledge_pack(destination,pack)
    payload=json.loads((destination/"data"/"user"/"tags.json").read_text(encoding="utf-8"))

    assert result["tags"]["merged_tag_redirect_conflicts"]==1
    assert payload["merged_tag_ids"]=={}


def test_category_details_dialog_keeps_validation_and_save_feedback_local(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication,QDialog,QLabel,QMessageBox
    from qt_app import category_workspace
    from qt_app.category_workspace import CategoryWorkspace

    class ImmediatePool:
        @staticmethod
        def start(task):task.run()

    app=QApplication.instance() or QApplication([])
    categories,tags,patterns=_workspace(tmp_path)
    workspace=CategoryWorkspace(tags,categories,patterns,pool=ImmediatePool())
    workspace.show(); app.processEvents()
    workspace.selected_key=("category","eyes")
    workspace._show_details(workspace.selected_key)
    decisions=iter((QMessageBox.No,QMessageBox.Yes))
    monkeypatch.setattr(category_workspace.QMessageBox,"question",lambda *_:next(decisions))

    def exercise_dialog(dialog):
        dialog.show(); app.processEvents()
        feedback=dialog.findChild(QLabel,"categoryEditStatus")
        assert feedback is not None and "save automatically" in feedback.text()
        workspace.category_name.clear()
        workspace._stage_details()
        assert feedback.isVisible() and feedback.text()==workspace.context_status.text()
        assert "name" in feedback.text().lower()
        dialog.reject()
        assert dialog.isVisible() and workspace.category_name.text()==""
        dialog.close()
        assert not dialog.isVisible()
        assert workspace.category_name.text()=="Eyes"
        return QDialog.Rejected

    monkeypatch.setattr(QDialog,"exec",exercise_dialog)
    try:
        workspace._focus_category_details(); app.processEvents()
        assert workspace.category_fields.parent() is workspace.inspector
        assert categories.get("eyes").name=="Eyes"

        def save_in_dialog(dialog):
            dialog.show(); app.processEvents()
            feedback=dialog.findChild(QLabel,"categoryEditStatus")
            workspace.category_description.setPlainText("A saved explanation")
            workspace._stage_details(); app.processEvents()
            assert "Saved category details" in feedback.text()
            assert feedback.accessibleName()==feedback.text()
            assert categories.get("eyes").description=="A saved explanation"
            dialog.reject()
            return QDialog.Rejected

        monkeypatch.setattr(QDialog,"exec",save_in_dialog)
        workspace._focus_category_details(); app.processEvents()
        workspace._show_details(("category","eyes"))
        assert workspace.category_description.toPlainText()=="A saved explanation"

        monkeypatch.setattr(
            workspace.session,"save",
            lambda **_kwargs:(_ for _ in ()).throw(RuntimeError("simulated category edit failure")),
        )

        def fail_in_dialog(dialog):
            dialog.show(); app.processEvents()
            feedback=dialog.findChild(QLabel,"categoryEditStatus")
            workspace.category_description.setPlainText("An unsaved explanation")
            workspace._stage_details(); app.processEvents()
            assert "was not saved" in feedback.text()
            assert "restored live System Knowledge" in feedback.text()
            assert workspace.category_description.toPlainText()=="A saved explanation"
            assert categories.get("eyes").description=="A saved explanation"
            dialog.reject()
            return QDialog.Rejected

        monkeypatch.setattr(QDialog,"exec",fail_in_dialog)
        workspace._focus_category_details(); app.processEvents()
    finally:workspace.close()


def test_category_details_dialog_waits_for_automatic_save_before_close(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication,QDialog,QDialogButtonBox,QLabel
    from qt_app.category_workspace import CategoryWorkspace

    class HeldPool:
        task=None
        def start(self,task):self.task=task

    app=QApplication.instance() or QApplication([])
    categories,tags,patterns=_workspace(tmp_path)
    pool=HeldPool()
    workspace=CategoryWorkspace(tags,categories,patterns,pool=pool)
    workspace.show(); app.processEvents()
    workspace.selected_key=("category","eyes")
    workspace._show_details(workspace.selected_key)

    def exercise_dialog(dialog):
        dialog.show(); app.processEvents()
        workspace.category_description.setPlainText("Wait for the saved result")
        workspace._stage_details(); app.processEvents()
        feedback=dialog.findChild(QLabel,"categoryEditStatus")
        buttons=dialog.findChild(QDialogButtonBox)
        assert "Saving" in feedback.text()
        assert not buttons.isEnabled()
        dialog.reject()
        assert dialog.isVisible() and "Wait" in feedback.text()
        assert categories.get("eyes").description==""
        pool.task.run(); app.processEvents()
        assert buttons.isEnabled()
        assert "Saved category details" in feedback.text()
        dialog.reject()
        assert not dialog.isVisible()
        return QDialog.Rejected

    monkeypatch.setattr(QDialog,"exec",exercise_dialog)
    try:
        workspace._focus_category_details(); app.processEvents()
        assert categories.get("eyes").description=="Wait for the saved result"
    finally:workspace.close()


def test_category_workspace_reuses_chips_gallery_and_quiet_mouse_actions(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication,QLabel,QMenu
    from unittest.mock import Mock
    from qt_app import category_workspace
    from qt_app.category_workspace import CategoryWorkspace

    class ImmediatePool:
        @staticmethod
        def start(task):task.run()
    class Index:
        @staticmethod
        def all_records():
            return [
                SimpleNamespace(path=str(tmp_path/"eyes.png"),tags=["azure eyes"]),
                SimpleNamespace(path=str(tmp_path/"hair.png"),tags=["black hair"]),
                SimpleNamespace(path=str(tmp_path/"other.png"),tags=["solo"]),
            ]

    app=QApplication.instance() or QApplication([])
    categories,tags,patterns=_workspace(tmp_path)
    eye_tag=tags.find("blue eyes"); eye_tag.aliases.append("azure eyes"); tags._rebuild_lookup(); tags.save()
    announcements=Mock(); monkeypatch.setattr(category_workspace,"announce_accessibly",announcements)
    workspace=CategoryWorkspace(tags,categories,patterns,image_index_provider=Index,pool=ImmediatePool()); workspace.show(); app.processEvents()
    try:
        assert [workspace.views.tabText(index) for index in range(workspace.views.count())]==["Category Structure"]
        assert workspace.views.tabBar().isHidden()
        assert workspace.views.property("learningTopicId")=="system-knowledge.category-workspace"
        assert not any(button.isVisible() for button in workspace.sequence.move_buttons.values())
        assert workspace.search.accessibleName()=="Search Category Workspace"
        assert "aliases" in workspace.search.accessibleDescription()
        assert workspace.views.accessibleName()=="Category Structure"
        assert not hasattr(workspace,"save_button")
        assert workspace.status.text().startswith("All category changes are saved.")
        assert workspace.move_button.accessibleDescription()
        assert workspace.search.nextInFocusChain() is workspace.move_button
        assert workspace.move_button.nextInFocusChain() is workspace.actions_button

        workspace.selected_key=("category","appearance"); workspace._show_details(workspace.selected_key); app.processEvents()
        assert workspace.category_fields.isHidden()
        assert set(workspace.gallery.cards)=={str(tmp_path/"eyes.png"),str(tmp_path/"hair.png")}
        assert "#204060" in workspace.category_color_swatch.styleSheet()
        assert workspace.category_color_swatch.accessibleName()=="Category own color #204060, selected"
        workspace.color_policy.setCurrentIndex(workspace.color_policy.findData("none")); workspace._update_color_controls()
        assert workspace.category_color_swatch.accessibleName()=="Category own color #204060, stored but inactive"
        workspace.color_policy.setCurrentIndex(workspace.color_policy.findData("own")); workspace._update_color_controls()
        workspace.selected_key=("category","eyes"); workspace._show_details(workspace.selected_key); app.processEvents()
        assert set(workspace.gallery.cards)=={str(tmp_path/"eyes.png")}
        assert workspace.membership_search.isVisible() and "Eyes" in workspace.membership_search.placeholderText()
        assert "alias" in workspace.membership_search.accessibleDescription()
        filter_generation=workspace._gallery_generation; workspace.membership_search.setText("azure"); app.processEvents()
        assert workspace.selected_key==("category","eyes") and [chip.value for chip in workspace.membership_chips._chips]==["blue eyes"]
        assert workspace.membership_label.text()=="Direct SDXL Tags — 1 of 1 match the category filter"
        assert workspace._gallery_generation==filter_generation and set(workspace.gallery.cards)=={str(tmp_path/"eyes.png")}
        workspace.membership_search.setText("not present"); app.processEvents()
        assert not workspace.membership_chips._chips and workspace.membership_label.text()=="Direct SDXL Tags — 0 of 1 match the category filter"
        workspace.membership_search.clear(); app.processEvents()
        workspace._examples_loaded((workspace._gallery_generation-1,("category","appearance"),[str(tmp_path/"other.png")],"Stale examples"))
        assert set(workspace.gallery.cards)=={str(tmp_path/"eyes.png")}
        chip=workspace.membership_chips._chips[0]
        assert chip.draggable
        assert chip.findChild(QLabel).testAttribute(Qt.WA_TransparentForMouseEvents)
        assert not workspace.category_color.isEnabled() and workspace.color_policy.currentData()=="parent_lighter"
        gallery_generation=workspace._gallery_generation; gallery_card=workspace.gallery.cards[str(tmp_path/"eyes.png")]
        structure_refresh=Mock(wraps=workspace.refresh_structure); sequence_refresh=Mock(wraps=workspace.sequence.refresh)
        workspace.refresh_structure=structure_refresh; workspace.sequence.refresh=sequence_refresh
        workspace.category_description.insertPlainText(" reviewed"); workspace._flush_details(); app.processEvents()
        assert structure_refresh.call_count==0 and sequence_refresh.call_count==0
        assert workspace._gallery_generation==gallery_generation
        assert workspace.gallery.cards[str(tmp_path/"eyes.png")] is gallery_card
        workspace.category_name.setText("Eyes reviewed"); workspace._stage_details(); app.processEvents()
        assert structure_refresh.call_count==1 and sequence_refresh.call_count==1
        assert workspace._gallery_generation==gallery_generation
        assert workspace.gallery.cards[str(tmp_path/"eyes.png")] is gallery_card
        assert announcements.call_count>=1
        assert workspace.status.accessibleName()==workspace.status.text()

        details={}
        def edit_category_details(dialog):
            dialog.show(); app.processEvents()
            details["title"]=dialog.windowTitle(); details["parent"]=workspace.category_fields.parent()
            details["scroll"]=dialog.findChild(category_workspace.QScrollArea)
            details["sections"]=[group.title() for group in dialog.findChildren(category_workspace.QGroupBox)]
            assert not workspace.category_fields.isHidden()
            assert workspace.category_parent_label.text()=="Parent category"
            assert workspace.category_parent_value.isHidden()
            assert workspace.category_base_tag.isHidden()
            assert workspace.category_sensitivity.isHidden()
            assert workspace.category_color_row.isHidden()
            assert workspace.category_advanced_group.isHidden()
            assert not workspace.reusable_group.isVisible()
            assert not workspace.base_group.isVisible()
            assert not workspace.sensitivity_group.isVisible()
            assert "Base SDXL Tag" in workspace.category_effective_summary.text()
            assert "content-sensitivity" in workspace.category_effective_summary.text()
            assert "Reusable collection:" in workspace.category_effective_summary.text()
            assert details["scroll"].horizontalScrollBar().maximum()==0
            workspace.category_advanced_toggle.click(); app.processEvents()
            assert not workspace.category_advanced_group.isHidden()
            assert workspace.reusable_group.isVisible()
            assert workspace.base_group.isVisible()
            assert workspace.sensitivity_group.isVisible()
            assert workspace.reset_member_broader_tags.text()=="Review Member Broader Tag Overrides…"
            workspace.category_description.setPlainText("Edited in focused category details")
            workspace._stage_details()
            return category_workspace.QDialog.Rejected
        monkeypatch.setattr(category_workspace.QDialog,"exec",edit_category_details)
        menu=QMenu(); workspace._fill_actions_menu(menu); actions={action.text():action for action in menu.actions()}
        assert actions["Edit Category Details…"].isEnabled()
        actions["Edit Category Details…"].trigger(); app.processEvents()
        assert details["title"]=="Edit Category — Eyes reviewed" and details["parent"] is not workspace.inspector
        assert details["scroll"] is not None
        assert details["sections"]==[
            "Basics","Appearance","Category meaning and classification options",
            "Reusable values","Base meaning","Content sensitivity","Advanced maintenance",
        ]
        assert workspace.category_fields.parent() is workspace.inspector and workspace.category_fields.isHidden()
        assert workspace.session.get("eyes").description=="Edited in focused category details"

        opened=[]; monkeypatch.setattr(category_workspace.QDialog,"exec",lambda dialog:opened.append(dialog.windowTitle()) or category_workspace.QDialog.Rejected)
        workspace.open_caption_arrangement(("tag",eye_tag.id)); app.processEvents()
        assert opened==["Arrange Caption Order"] and workspace.sequence.parent() is workspace.sequence_holder
        assert workspace.structure_tree.currentItem().data(0,Qt.UserRole)==("category","eyes")
        assert workspace.membership_chips._chips[0].value==eye_tag.display

        workspace.selected_key=("tag",eye_tag.id); workspace._show_details(workspace.selected_key); app.processEvents()
        menu=QMenu(); workspace._fill_actions_menu(menu)
        assert "Open Matching Images in Dataset…" in [action.text() for action in menu.actions()]
        assert set(workspace.gallery.cards)=={str(tmp_path/"eyes.png")}

        workspace.search.clear(); workspace.refresh_structure(); app.processEvents()
        appearance=_tree_item_for_key(workspace.structure_tree,("category","appearance"))
        eyes=next(appearance.child(index) for index in range(appearance.childCount()) if appearance.child(index).data(0,Qt.UserRole)==("category","eyes"))
        hair=next(appearance.child(index) for index in range(appearance.childCount()) if appearance.child(index).data(0,Qt.UserRole)==("category","hair"))
        workspace.structure_tree.clearSelection(); workspace.structure_tree.setCurrentItem(eyes); hair.setSelected(True); app.processEvents()
        assert not workspace.move_button.isEnabled() and "2 items selected" in workspace.status.text()
        menu=QMenu(); workspace._fill_actions_menu(menu); actions={action.text():action for action in menu.actions()}
        assert actions["Preview Merge…"].isEnabled()
        assert not actions["Edit Category Details…"].isEnabled() and not actions["Move Category…"].isEnabled()
    finally:
        workspace.close(); app.processEvents()


def test_category_delete_action_has_menu_parity_exact_preview_and_top_level_destination(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication,QMenu,QMessageBox
    from qt_app.category_workspace import CategoryWorkspace

    app=QApplication.instance() or QApplication([]); categories,tags,patterns=_workspace(tmp_path)
    class ImmediatePool:
        @staticmethod
        def start(task):task.run()
    workspace=CategoryWorkspace(tags,categories,patterns,pool=ImmediatePool()); workspace.show(); app.processEvents()
    questions=[]
    monkeypatch.setattr(QMessageBox,"question",lambda *args:(questions.append(args),QMessageBox.Yes)[1])
    try:
        eyes=workspace.structure_tree.findItems("Eyes",Qt.MatchExactly|Qt.MatchRecursive,0)[0]
        workspace.structure_tree.clearSelection()
        workspace.structure_tree.setCurrentItem(eyes)
        eyes.setSelected(True); app.processEvents()
        menu=QMenu(); workspace._fill_actions_menu(menu)
        delete=next(action for action in menu.actions() if action.text()=="Delete Category…")
        assert delete.isEnabled() and "promotion" in delete.toolTip()

        workspace._delete_selected_category(); app.processEvents()
        assert workspace.session.get("eyes") is None and workspace.selected_key==("category","appearance")
        assert not workspace.has_unsaved_changes() and questions
        preview=questions[-1][2]
        assert "Move 0 direct child categories, 1 direct SDXL Tag, and 1 reusable pattern to Appearance" in preview
        assert "saves the System Knowledge transaction automatically" in preview and "Image Knowledge" in preview

        workspace._undo(); app.processEvents(); assert workspace.session.get("eyes") is not None
        assert CategoryRegistry(categories.default_path,categories.user_path).get("eyes") is not None
        scene=workspace.structure_tree.findItems("Scene",Qt.MatchExactly|Qt.MatchRecursive,0)[0]
        workspace.structure_tree.clearSelection(); workspace.structure_tree.setCurrentItem(scene); scene.setSelected(True); app.processEvents()
        chosen=[]
        monkeypatch.setattr(workspace,"_choose_category",lambda title,label,choices:(chosen.append((title,label,choices)),("appearance",True))[1])
        workspace._delete_selected_category(); app.processEvents()
        assert chosen and workspace.session.get("scene") is None and workspace.selected_key==("category","appearance")
    finally:
        workspace.close(); app.processEvents()


def test_category_add_tag_action_is_visible_destination_scoped_and_respects_pending_save(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication,QMenu
    from qt_app.category_workspace import CategoryWorkspace

    app=QApplication.instance() or QApplication([]); categories,tags,patterns=_workspace(tmp_path); workspace=CategoryWorkspace(tags,categories,patterns); workspace.show(); app.processEvents()
    try:
        workspace.selected_key=("category","eyes"); workspace._show_details(workspace.selected_key,refresh_examples=False); workspace._refresh_actions(); app.processEvents()
        requested=[]; workspace.add_tag_requested.connect(requested.append)
        assert workspace.add_tag_button.isVisible() and workspace.add_tag_button.isEnabled()
        assert "existing known" in workspace.add_tag_button.toolTip()
        workspace.add_tag_button.click(); assert requested==["eyes"]
        menu=QMenu(); workspace._fill_actions_menu(menu); add=next(action for action in menu.actions() if action.text()=="Add Tag…")
        assert add.isEnabled() and "existing known" in add.toolTip()

        workspace.session.create_category("Pending structure"); workspace._refresh_actions(); app.processEvents()
        assert workspace.add_tag_button.isVisible() and not workspace.add_tag_button.isEnabled()
        menu=QMenu(); workspace._fill_actions_menu(menu); add=next(action for action in menu.actions() if action.text()=="Add Tag…")
        assert not add.isEnabled() and "automatic save" in add.toolTip()
        workspace.session.reset(); workspace.selected_key=("tag",tags.find("blue eyes").id); workspace._show_details(workspace.selected_key,refresh_examples=False); app.processEvents()
        assert not workspace.add_tag_button.isVisible()
    finally:
        workspace.close(); app.processEvents()


def test_category_creation_dialog_uses_verified_workspace_save_and_parent_path(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from core import CategoryRegistry
    from qt_app.category_workspace import CategoryCreationDialog,CategoryWorkspace

    class ImmediatePool:
        @staticmethod
        def start(task):task.run()

    app=QApplication.instance() or QApplication([])
    categories,tags,patterns=_workspace(tmp_path)
    workspace=CategoryWorkspace(tags,categories,patterns,pool=ImmediatePool())
    workspace.show(); app.processEvents()

    def create(dialog):
        assert dialog.windowTitle()=="Create Category"
        assert "own verified System Knowledge change" in dialog.explanation.text()
        dialog.name.setText("Highlights")
        dialog.parent_choice.setCurrentIndex(dialog.parent_choice.findData("eyes"))
        dialog.create_button.click(); app.processEvents()
        return dialog.result()

    monkeypatch.setattr(CategoryCreationDialog,"exec",create)
    try:
        created=workspace.create_category_dialog(parent=workspace)
        assert created and created[1].endswith("Highlights") and "Eyes" in created[1]
        restored=CategoryRegistry(categories.default_path,categories.user_path)
        assert restored.get(created[0]).name=="Highlights"
        assert restored.get(created[0]).parent_id=="eyes"
        assert not workspace.has_unsaved_changes()
        assert "Saved new category Highlights" in workspace.status.text()
    finally:
        workspace.close(); app.processEvents()


def test_category_creation_failure_reloads_and_retries_without_partial_category(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from core import CategoryRegistry
    from qt_app.category_workspace import CategoryCreationDialog,CategoryWorkspace

    class ImmediatePool:
        @staticmethod
        def start(task):task.run()

    app=QApplication.instance() or QApplication([])
    categories,tags,patterns=_workspace(tmp_path)
    workspace=CategoryWorkspace(tags,categories,patterns,pool=ImmediatePool())
    workspace.show(); app.processEvents()
    original_save=workspace.session.save
    monkeypatch.setattr(
        workspace.session,"save",
        lambda **_kwargs:(_ for _ in ()).throw(RuntimeError("simulated category save failure")),
    )

    def fail_then_retry(dialog):
        dialog.name.setText("Lighting effects")
        dialog.create_button.click(); app.processEvents()
        assert "simulated category save failure" in dialog.status.text()
        assert dialog.create_button.isEnabled()
        assert CategoryRegistry(categories.default_path,categories.user_path).find_id_by_label("Lighting effects") is None
        # Failure reloads a clean live session, so the second attempt uses the
        # normal verified writer rather than retrying poisoned staged state.
        assert workspace.session.save.__func__ is original_save.__func__
        dialog.create_button.click(); app.processEvents()
        return dialog.result()

    monkeypatch.setattr(CategoryCreationDialog,"exec",fail_then_retry)
    try:
        created=workspace.create_category_dialog(parent=workspace)
        assert created and created[1]=="Lighting effects"
        restored=CategoryRegistry(categories.default_path,categories.user_path)
        assert restored.get(created[0]).name=="Lighting effects"
        assert len([record for record in restored.categories.values() if record.name=="Lighting effects"])==1
        assert not workspace.has_unsaved_changes()
    finally:
        workspace.close(); app.processEvents()


def test_category_creation_cancel_and_duplicate_leave_saved_categories_unchanged(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication,QDialog
    from core import CategoryRegistry
    from qt_app.category_workspace import CategoryCreationDialog,CategoryWorkspace

    class ImmediatePool:
        @staticmethod
        def start(task):task.run()

    app=QApplication.instance() or QApplication([])
    categories,tags,patterns=_workspace(tmp_path)
    workspace=CategoryWorkspace(tags,categories,patterns,pool=ImmediatePool())
    workspace.show(); app.processEvents()
    before=tuple(categories.choices())
    monkeypatch.setattr(CategoryCreationDialog,"exec",lambda dialog:QDialog.Rejected)
    try:
        assert workspace.create_category_dialog(parent=workspace,initial_name="Cancelled") is None
        assert tuple(CategoryRegistry(categories.default_path,categories.user_path).choices())==before

        def duplicate(dialog):
            dialog.name.setText("Eyes")
            dialog.parent_choice.setCurrentIndex(dialog.parent_choice.findData("appearance"))
            dialog.create_button.click(); app.processEvents()
            assert "already exists" in dialog.status.text()
            dialog.reject(); return dialog.result()

        monkeypatch.setattr(CategoryCreationDialog,"exec",duplicate)
        assert workspace.create_category_dialog(parent=workspace) is None
        assert tuple(CategoryRegistry(categories.default_path,categories.user_path).choices())==before
        assert not workspace.has_unsaved_changes()
    finally:
        workspace.close(); app.processEvents()


def test_category_structure_double_click_reuses_category_and_tag_edit_commands(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication,QTreeWidgetItem
    from unittest.mock import Mock
    from qt_app.category_workspace import CategoryWorkspace

    app=QApplication.instance() or QApplication([])
    categories,tags,patterns=_workspace(tmp_path)
    workspace=CategoryWorkspace(
        tags,categories,patterns,image_index_provider=lambda:None,
    )
    workspace.show(); app.processEvents()
    try:
        workspace.selected_key=("category","eyes")
        workspace.refresh_structure(); app.processEvents()
        category_item=workspace.structure_tree.currentItem()
        assert category_item.data(0,Qt.UserRole)==("category","eyes")
        open_category=Mock()
        workspace._focus_category_details=open_category
        workspace.structure_tree.itemDoubleClicked.emit(category_item,0)
        open_category.assert_called_once_with()

        tag=tags.find("blue eyes")
        tag_item=QTreeWidgetItem((tag.display,"1","Override"))
        tag_item.setData(0,Qt.UserRole,("tag",tag.id))
        category_item.addChild(tag_item)
        workspace.structure_tree.clearSelection()
        workspace.structure_tree.setCurrentItem(tag_item)
        tag_item.setSelected(True)
        workspace.selected_key=("tag",tag.id)
        opened=[]; workspace.edit_tag_requested.connect(opened.append)
        workspace.structure_tree.itemDoubleClicked.emit(tag_item,0)
        assert opened==[tag.id]

        # A multi-selection keeps the existing selection-wide Actions behavior;
        # double-click must not guess which category to edit.
        workspace.refresh_structure(); app.processEvents()
        items=[]
        pending=[
            workspace.structure_tree.topLevelItem(index)
            for index in range(workspace.structure_tree.topLevelItemCount())
        ]
        while pending and len(items)<2:
            item=pending.pop(0)
            if item.data(0,Qt.UserRole) and item.data(0,Qt.UserRole)[0]=="category":
                items.append(item)
            pending.extend(item.child(index) for index in range(item.childCount()))
        workspace.structure_tree.clearSelection()
        workspace.structure_tree.setCurrentItem(items[0])
        for item in items:item.setSelected(True)
        workspace._activate_structure_item(items[0],0)
        open_category.assert_called_once_with()
    finally:
        workspace.close(); app.processEvents()


def test_category_workspace_autosave_never_executes_external_projection_handoff(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication,QMessageBox
    from qt_app.category_workspace import CategoryWorkspace

    class Index:
        @staticmethod
        def all_records():return [SimpleNamespace(path=str(tmp_path/"eyes.png"),tags=["blue eyes"])]

    class ImmediatePool:
        @staticmethod
        def start(task):task.run()
    app=QApplication.instance() or QApplication([]); categories,tags,patterns=_workspace(tmp_path)
    workspace=CategoryWorkspace(tags,categories,patterns,image_index_provider=Index,pool=ImmediatePool()); workspace.show(); app.processEvents()
    try:
        tag_id=tags.find("blue eyes").id
        opened=[]; workspace.open_automation_requested.connect(opened.append)

        assert workspace.apply_tag_category_change((tag_id,),"scene")
        app.processEvents()

        assert not opened and not workspace.has_unsaved_changes()
        assert tags.find("blue eyes").category=="scene"
        assert not hasattr(workspace,"update_captions_requested") and not hasattr(workspace,"review_organization_requested")
    finally:
        workspace.close(); app.processEvents()


def test_caption_arrangement_saves_automatically_when_temporary_window_closes(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication,QDialog
    from core import TagDatabase
    from qt_app import category_workspace
    from qt_app.category_workspace import CategoryWorkspace

    class ImmediatePool:
        @staticmethod
        def start(task):task.run()

    app=QApplication.instance() or QApplication([]); categories,tags,patterns=_workspace(tmp_path)
    extra=tags.add_known_tag("green eyes",category="eyes"); tags.save()
    image=tmp_path/"green.png"
    index=SimpleNamespace(all_records=lambda:(
        SimpleNamespace(path=image,tags=["green eyes"]),
    ))
    workspace=CategoryWorkspace(
        tags,categories,patterns,pool=ImmediatePool(),
        image_index_provider=lambda:index,
    ); workspace.show(); app.processEvents()
    saved=[]; workspace.routine_change_saved.connect(saved.append)
    original=[record.id for record in workspace.session.tag_order("eyes")]
    moved=original[-1]
    def arrange(_dialog):
        workspace.sequence.session.move_tags((moved,),0)
        return QDialog.Rejected
    monkeypatch.setattr(category_workspace.QDialog,"exec",arrange)
    try:
        workspace.open_caption_arrangement(("tag",extra.id)); app.processEvents()
        assert not workspace.has_unsaved_changes()
        assert workspace.session.tag_order("eyes")[0].id==moved
        restored=TagDatabase(tags.path); restored.apply_category_ordering(categories)
        assert workspace.session.tag_order("eyes")[0].ordering.to_dict()==restored.tags[moved].ordering.to_dict()
        assert "Saved caption-order changes" in workspace.status.text()
        assert "Review Related Updates" in workspace.status.text()
        assert len(saved)==1 and saved[0]["kind"]=="caption_order"
        assert saved[0]["impact"].affected_tag_ids==(moved,)
        assert saved[0]["impact"].affected_image_paths==(str(image),)
    finally:
        workspace.close(); app.processEvents()


def test_category_move_publishes_exact_projection_impact(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from qt_app.category_workspace import CategoryWorkspace

    class ImmediatePool:
        @staticmethod
        def start(task):task.run()

    app=QApplication.instance() or QApplication([])
    categories,tags,patterns=_workspace(tmp_path)
    blue=tags.find("blue eyes"); image=tmp_path/"blue.png"
    index=SimpleNamespace(all_records=lambda:(
        SimpleNamespace(path=image,tags=["blue eyes"]),
    ))
    workspace=CategoryWorkspace(
        tags,categories,patterns,pool=ImmediatePool(),
        image_index_provider=lambda:index,
    ); workspace.show(); app.processEvents()
    saved=[]; workspace.routine_change_saved.connect(saved.append)
    try:
        assert workspace.apply_tag_category_change((blue.id,),"scene")
        app.processEvents()

        assert len(saved)==1 and saved[0]["kind"]=="tag_membership"
        assert saved[0]["impact"].affected_tag_ids==(blue.id,)
        assert saved[0]["impact"].affected_image_paths==(str(image),)
        assert "Review Related Updates" in workspace.status.text()
    finally:
        workspace.close(); app.processEvents()


@pytest.mark.parametrize("tag_count",(10_050,20_000))
def test_category_workspace_bounds_more_than_ten_thousand_tags(monkeypatch,tmp_path,tag_count):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    from qt_app.category_workspace import CategoryWorkspace
    from qt_app.knowledge_page import AddTagToCategoryDialog

    app=QApplication.instance() or QApplication([])
    categories,tags,patterns=_workspace(tmp_path)
    tags.tags={f"bulk_{index}":TagRecord(id=f"bulk_{index}",display=f"bulk tag {index:05d}",category="eyes") for index in range(tag_count)}
    tags._rebuild_lookup(); tags.save()
    started=time.perf_counter(); workspace=CategoryWorkspace(tags,categories,patterns,image_index_provider=lambda:None); workspace.show(); app.processEvents()
    try:
        workspace.selected_key=("category","eyes"); workspace._show_details(workspace.selected_key); workspace.refresh_structure(); app.processEvents()
        assert len(workspace.membership_chips._chips)==200
        gallery_generation=workspace._gallery_generation; stage_started=time.perf_counter()
        workspace.category_color.setText("#315A78"); workspace.color_policy.setCurrentIndex(workspace.color_policy.findData("own")); workspace._stage_details(); stage_elapsed=time.perf_counter()-stage_started
        app.processEvents()
        assert stage_elapsed<0.2
        deadline=time.perf_counter()+5
        while workspace._automatic_save_task is not None and time.perf_counter()<deadline:QTest.qWait(10); app.processEvents()
        assert workspace._automatic_save_task is None
        assert workspace._gallery_generation==gallery_generation
        assert "#315a78" in workspace.membership_chips._chips[0].styleSheet()
        assert "#315A78" in workspace.category_color_swatch.styleSheet()
        assert workspace.category_color_swatch.accessibleName()=="Category own color #315A78, selected"
        filter_started=time.perf_counter(); workspace.membership_search.setText(f"bulk tag {tag_count-1:05d}"); filter_elapsed=time.perf_counter()-filter_started
        assert filter_elapsed<0.2 and [chip.stable_id for chip in workspace.membership_chips._chips]==[f"bulk_{tag_count-1}"]
        assert workspace.membership_label.text()==f"Direct SDXL Tags — 1 of {tag_count:,} match the category filter"
        assert workspace._gallery_generation==gallery_generation
        add_dialog=AddTagToCategoryDialog(workspace.session.all_tags(),workspace.session,"eyes")
        picker_started=time.perf_counter(); add_dialog.search.setText(f"bulk tag {tag_count-1:05d}"); picker_elapsed=time.perf_counter()-picker_started
        assert picker_elapsed<0.2 and add_dialog.results.topLevelItemCount()==1
        assert add_dialog.result_summary.text()=="1 matching known SDXL Tag across all categories."
        add_dialog.close()
        selected_tag_id=f"bulk_{tag_count-1}"
        workspace.selected_key=("tag",selected_tag_id)
        workspace.search.setText("bulk tag")
        QTest.qWait(workspace.SEARCH_DEBOUNCE_MS+40); app.processEvents()
        materialized=0; pending=[workspace.structure_tree.topLevelItem(index) for index in range(workspace.structure_tree.topLevelItemCount())]
        while pending:
            item=pending.pop(); key=item.data(0,Qt.UserRole)
            if key and key[0]=="tag":materialized+=1
            pending.extend(item.child(index) for index in range(item.childCount()))
        assert materialized==0
        assert workspace.structure_tree.currentItem().data(0,Qt.UserRole)==("category","eyes")
        assert workspace.selected_key==("tag",selected_tag_id)
        assert f"{tag_count:,} matching SDXL Tag(s) across 1 category" in workspace.status.text()

        workspace.selected_key=("category","eyes"); workspace.search.clear(); workspace.views.setCurrentIndex(1); app.processEvents()
        category=workspace.sequence._find_item(("category","eyes")); assert category is not None and category.childCount()==0
        expand_started=time.perf_counter(); category.setExpanded(True); expand_elapsed=time.perf_counter()-expand_started
        assert expand_elapsed<0.2
        assert sum(category.child(index).data(0,Qt.UserRole)[0]=="tag" for index in range(category.childCount()))==workspace.sequence.FETCH_BATCH
        load_more=next(category.child(index) for index in range(category.childCount()) if category.child(index).data(0,Qt.UserRole)[0]=="load_more")
        assert f"100 of {tag_count:,} shown" in load_more.text(1)
        more_started=time.perf_counter(); workspace.sequence._activate_item(load_more); more_elapsed=time.perf_counter()-more_started
        assert more_elapsed<0.2
        assert sum(category.child(index).data(0,Qt.UserRole)[0]=="tag" for index in range(category.childCount()))==workspace.sequence.FETCH_BATCH*2
        assert time.perf_counter()-started<12
    finally:
        workspace.close(); app.processEvents()


def test_category_workspace_global_search_coalesces_large_typeahead(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    from qt_app.category_workspace import CategoryWorkspace

    app=QApplication.instance() or QApplication([])
    categories,tags,patterns=_workspace(tmp_path)
    tag_count=20_000
    tags.tags={
        f"bulk_{index}":TagRecord(
            id=f"bulk_{index}",display=f"bulk tag {index:05d}",category="eyes",
        ) for index in range(tag_count)
    }
    tags._rebuild_lookup(); tags.save()
    workspace=CategoryWorkspace(tags,categories,patterns,image_index_provider=lambda:None)
    workspace.show(); app.processEvents()
    try:
        selected_tag_id=f"bulk_{tag_count-1}"
        workspace.selected_key=("tag",selected_tag_id)
        workspace.refresh_structure(); app.processEvents()
        refresh_structure=workspace.refresh_structure; refreshes=[]

        def counted_refresh():
            refreshes.append(time.perf_counter())
            return refresh_structure()

        workspace.refresh_structure=counted_refresh
        workspace.search.setFocus()
        started=time.perf_counter()
        QTest.keyClicks(workspace.search,f"bulk tag {tag_count-1:05d}")
        interaction_elapsed=time.perf_counter()-started
        app.processEvents()
        assert interaction_elapsed<0.2
        assert refreshes==[]

        QTest.qWait(workspace.SEARCH_DEBOUNCE_MS+40); app.processEvents()
        assert len(refreshes)==1
        assert workspace.selected_key==("tag",selected_tag_id)
        assert f"1 matching SDXL Tag(s) across 1 category" in workspace.status.text()

        QTest.keyClick(workspace.search,Qt.Key_A,Qt.ControlModifier)
        QTest.keyClick(workspace.search,Qt.Key_Backspace); app.processEvents()
        assert len(refreshes)==2
        assert workspace.selected_key==("tag",selected_tag_id)
    finally:
        workspace.close(); app.processEvents()


def test_category_workspace_searchable_move_health_navigation_and_deep_hierarchy(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication,QDialog,QMessageBox
    from qt_app.category_workspace import CategoryWorkspace

    app=QApplication.instance() or QApplication([])
    categories,tags,patterns=_workspace(tmp_path)
    workspace=CategoryWorkspace(tags,categories,patterns,image_index_provider=lambda:None); workspace.show(); app.processEvents()
    try:
        parent="eyes"
        for depth in range(30):
            record=workspace.session.create_category(f"Deep level {depth:02d} — 階層",parent_id=parent,color_policy="parent_lighter")
            parent=record.id
        workspace.session.change_tag_categories((tags.find("blue eyes").id,),parent)
        workspace.selected_key=("category",parent); workspace.refresh_all(); workspace._show_details(workspace.selected_key); app.processEvents()
        assert workspace.session.path_label(parent).count(" → ")==31
        color,source,color_depth,policy=workspace.session.effective_color(parent)
        assert color.startswith("#") and source=="appearance" and color_depth==31 and policy=="parent_lighter"
        assert workspace.structure_tree.currentItem().data(0,Qt.UserRole)==("category",parent)
        assert "Deep level 29" in workspace.structure_tree.currentItem().toolTip(0)
        workspace.search.setText("Deep level 29")
        QTest.qWait(workspace.SEARCH_DEBOUNCE_MS+40); app.processEvents()
        assert workspace.membership_label.text()=="Direct SDXL Tags — 0 of 1 match the current search"

        monkeypatch.setattr(QDialog,"exec",lambda *_:QDialog.Accepted)
        target,accepted=workspace._choose_category("Move to Category","Destination category",[("Scene","scene")])
        assert accepted and target=="scene"

        workspace.search.clear(); workspace.selected_key=("category","eyes"); workspace.refresh_structure()
        workspace.structure_tree.clearSelection()
        eyes_item=_tree_item_for_key(workspace.structure_tree,("category","eyes"))
        workspace.structure_tree.setCurrentItem(eyes_item)
        eyes_item.setSelected(True); app.processEvents()
        chosen={}
        def choose(_title,_label,choices):
            chosen["choices"]=choices
            return "scene",True
        workspace._choose_category=choose
        monkeypatch.setattr(QMessageBox,"question",lambda *_:QMessageBox.Yes)
        workspace._move_to_category()
        assert workspace.session.get("eyes").parent_id=="scene"
        assert any(label=="Top level" and value is None for label,value in chosen["choices"])

        workspace.session.get("hair").name="Eyes"; workspace.session.get("hair").parent_id="scene"
        issues=workspace.session.structural_issue_records()
        duplicate=next(issue for issue in issues if issue.code=="duplicate_siblings")
        assert duplicate.record_keys==(("category","eyes"),("category","hair"))
        monkeypatch.setattr(QDialog,"exec",lambda *_:QDialog.Rejected)
        workspace._show_health_issues()
        workspace._reveal_health_issue(duplicate); app.processEvents()
        assert workspace.selected_key==("category","eyes")
        assert workspace.structure_tree.currentItem().data(0,Qt.UserRole)==("category","eyes")
    finally:
        workspace.close(); app.processEvents()


def test_category_editor_exposes_inherited_base_tag_and_sensitivity_as_tag_centered_controls(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtGui import QColor
    from PySide6.QtWidgets import QApplication
    from qt_app.category_workspace import CategoryWorkspace

    app=QApplication.instance() or QApplication([]); categories,tags,patterns=_workspace(tmp_path)
    base=tags.find("blue eyes")
    categories.update(
        "appearance",name="Appearance",parent_id=None,color=categories.get("appearance").color,
        color_policy=categories.get("appearance").color_policy,base_tag_id=base.id,base_tag_policy="own",
        sensitivity_rating="explicit",sensitivity_policy="own",
    )
    workspace=CategoryWorkspace(tags,categories,patterns,image_index_provider=lambda:None); workspace.show(); app.processEvents()
    try:
        class ImmediatePool:
            def start(self,task):task.run()
        workspace.pool=ImmediatePool()
        workspace.selected_key=("category","eyes"); workspace._show_details(workspace.selected_key); app.processEvents()
        assert workspace.base_tag_policy.currentData()=="inherit"
        assert workspace.sensitivity_policy.currentData()=="inherit"
        assert workspace.category_base_tag.isEnabled() and not workspace.category_sensitivity.isEnabled()
        assert workspace.category_base_tag.isHidden() and workspace.category_sensitivity.isHidden()
        assert workspace.category_color_row.isHidden()
        assert workspace.base_policy_status.text().startswith(
            "Base SDXL Tag: blue eyes — from Appearance; direct and descendant members"
        )
        assert "legacy scope preserved" in workspace.base_policy_status.text()
        assert workspace.category_base_scope.currentData()=="direct"
        assert workspace.category_base_scope.isHidden()
        assert workspace.sensitivity_policy_status.text()=="Rating: Explicit — from Appearance"
        assert "Base SDXL Tag: blue eyes — from Appearance" in workspace.category_policy_status.text()
        assert workspace.category_base_tag.add_button.text()=="Choose Base Tag…"
        assert workspace.category_base_tag.status.text()=="Select one SDXL Tag."

        choose_base=[]
        monkeypatch.setattr(workspace.category_base_tag,"_choose",lambda:choose_base.append(True))
        own_index=workspace.base_tag_policy.findData("own")
        workspace.base_tag_policy.setCurrentIndex(own_index)
        workspace.base_tag_policy.activated.emit(own_index); app.processEvents()
        assert choose_base==[True]
        assert workspace.base_tag_policy.currentData()=="inherit"
        assert workspace.base_policy_status.text().startswith(
            "Base SDXL Tag: blue eyes — from Appearance; direct and descendant members"
        )
        assert "unchanged" in workspace.status.text()
        assert CategoryRegistry(categories.default_path,categories.user_path).get("eyes").base_tag_policy=="inherit"

        assert workspace.category_base_tag._apply((base.id,)); app.processEvents()
        assert workspace.base_tag_policy.currentData()=="own"
        assert not workspace.category_base_tag.isHidden()
        assert not workspace.category_base_scope.isHidden()
        assert workspace.category_base_scope.currentData()=="direct"
        stored_payload=json.loads(
            categories.user_path.read_text(encoding="utf-8")
        )
        stored_eyes=next(
            item for item in stored_payload["categories"]
            if item["id"]=="eyes"
        )
        assert "base_tag_id" not in stored_eyes
        assert "base_tag_policy" not in stored_eyes
        restored_registry=CategoryRegistry(
            categories.default_path,categories.user_path,
        )
        restored_registry.configure_category_base_authority(
            RelationshipStore(tmp_path/"relationships.json").relationships.values(),
        )
        restored=restored_registry.direct_category_base("eyes")
        assert restored.policy=="own" and restored.base_tag_id==base.id
        assert restored.member_scope=="direct" and restored.scope_reviewed

        descendant_index=workspace.category_base_scope.findData("descendants")
        workspace.category_base_scope.setCurrentIndex(descendant_index)
        workspace.category_base_scope.activated.emit(descendant_index); app.processEvents()
        scoped=RelationshipStore(tmp_path/"relationships.json").relationships[
            restored.relationship_ids[0]
        ]
        assert dict(scoped.details)["member_scope"]=="descendants"

        workspace.category_base_tag._remove(base.id); app.processEvents()
        assert workspace.base_tag_policy.currentData()=="inherit"
        restored=CategoryRegistry(categories.default_path,categories.user_path).get("eyes")
        assert restored.base_tag_policy=="inherit" and restored.base_tag_id==""

        assert workspace.choose_color.isEnabled() and not workspace.category_color.isEnabled()
        monkeypatch.setattr("qt_app.category_workspace.QColorDialog.getColor",lambda *_args:QColor("#A1B2C3"))
        workspace._choose_color(); app.processEvents()
        assert workspace.color_policy.currentData()=="own" and workspace.category_color.isEnabled()
        assert not workspace.category_color_row.isHidden()
        restored=CategoryRegistry(categories.default_path,categories.user_path).get("eyes")
        assert restored.color_policy=="own" and restored.color=="#A1B2C3"

        workspace.selected_key=("category","appearance"); workspace._show_details(workspace.selected_key); app.processEvents()
        workspace.category_base_tag._remove(base.id); app.processEvents()
        assert workspace.base_tag_policy.currentData()=="none"
        restored=CategoryRegistry(categories.default_path,categories.user_path).get("appearance")
        assert restored.base_tag_policy=="none" and restored.base_tag_id==""
    finally:
        workspace.close(); app.processEvents()


def test_category_member_broader_tag_reset_dialog_previews_scope_and_autosaves(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication,QDialog
    from qt_app.category_workspace import CategoryBroaderTagResetDialog,CategoryWorkspace

    class ImmediatePool:
        @staticmethod
        def start(task):task.run()

    app=QApplication.instance() or QApplication([]); categories,tags,patterns=_workspace(tmp_path)
    anchor=tags.find("blue eyes"); explicit=tags.find("black hair")
    member=tags.add_known_tag("green eyes",category="eyes"); member.parent_id=explicit.id; tags.save()
    categories.update(
        "eyes",name="Eyes",parent_id="appearance",color_policy="parent_lighter",
        base_tag_id=anchor.id,base_tag_policy="own",
    )
    workspace=CategoryWorkspace(tags,categories,patterns,image_index_provider=lambda:None,pool=ImmediatePool()); workspace.show(); app.processEvents()
    try:
        workspace.selected_key=("category","eyes"); workspace._show_details(workspace.selected_key); app.processEvents()
        dialog=CategoryBroaderTagResetDialog(workspace.session,"eyes",workspace)
        assert dialog.plan().reset_tag_ids==(member.id,)
        assert "1 explicit override" in dialog.summary.text()
        assert member.id in dialog.details.toPlainText()
        assert "Image Knowledge" in dialog.explanation.text()
        assert dialog.reset_button.isEnabled()
        dialog.reject(); dialog.deleteLater(); app.processEvents()
        assert TagDatabase(tags.path).tags[member.id].parent_id==explicit.id

        monkeypatch.setattr(CategoryBroaderTagResetDialog,"exec",lambda *_:QDialog.Accepted)
        assert workspace._reset_member_broader_tag_overrides(); app.processEvents()
        restored=TagDatabase(tags.path)
        assert restored.tags[member.id].parent_id is None
        restored_categories=CategoryRegistry(categories.default_path,categories.user_path)
        assert restored.effective_base_tag(restored.tags[member.id],restored_categories)==(
            anchor.id,"eyes","inherited",
        )
        assert "Image data was not rewritten" in workspace.status.text()
    finally:
        workspace.close(); app.processEvents()


def test_category_base_chip_removal_failure_reloads_and_retry_saves(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from qt_app.category_workspace import CategoryWorkspace

    class ImmediatePool:
        @staticmethod
        def start(task):task.run()

    app=QApplication.instance() or QApplication([]); categories,tags,patterns=_workspace(tmp_path)
    base=tags.find("blue eyes")
    categories.update(
        "eyes",name="Eyes",parent_id="appearance",color_policy="parent_lighter",
        base_tag_id=base.id,base_tag_policy="own",
    )
    workspace=CategoryWorkspace(tags,categories,patterns,image_index_provider=lambda:None,pool=ImmediatePool()); workspace.show(); app.processEvents()
    try:
        workspace.selected_key=("category","eyes"); workspace._show_details(workspace.selected_key); app.processEvents()
        monkeypatch.setattr(workspace.session,"save",lambda **_kwargs:(_ for _ in ()).throw(RuntimeError("simulated base save failure")))
        workspace.category_base_tag._remove(base.id); app.processEvents()
        restored=CategoryRegistry(categories.default_path,categories.user_path).get("eyes")
        assert restored.base_tag_policy=="own" and restored.base_tag_id==base.id
        assert workspace.category_base_tag.values()==(base.id,)
        assert "no stale change left to retry" in workspace.status.text()

        workspace.category_base_tag._remove(base.id); app.processEvents()
        restored=CategoryRegistry(categories.default_path,categories.user_path).get("eyes")
        assert restored.base_tag_policy=="inherit" and restored.base_tag_id==""
    finally:
        workspace.close(); app.processEvents()


def test_category_name_autosaves_only_after_editing_finishes(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    from qt_app.category_workspace import CategoryWorkspace

    class ImmediatePool:
        @staticmethod
        def start(task):task.run()

    app=QApplication.instance() or QApplication([]); categories,tags,patterns=_workspace(tmp_path)
    workspace=CategoryWorkspace(tags,categories,patterns,image_index_provider=lambda:None,pool=ImmediatePool()); workspace.show(); app.processEvents()
    try:
        workspace.selected_key=("category","eyes"); workspace._show_details(workspace.selected_key); workspace.category_fields.show(); app.processEvents()
        workspace.category_name.setFocus(); QTest.keyClick(workspace.category_name,Qt.Key_A,Qt.ControlModifier); QTest.keyClicks(workspace.category_name,"Renamed Eyes")
        QTest.qWait(workspace._details_timer.interval()+100); app.processEvents()

        assert workspace.session.get("eyes").name=="Eyes"
        assert CategoryRegistry(categories.default_path,categories.user_path).get("eyes").name=="Eyes"
        assert workspace._category_name_dirty and workspace._automatic_save_task is None

        QTest.keyClick(workspace.category_name,Qt.Key_Tab); app.processEvents()
        assert workspace.session.get("eyes").name=="Renamed Eyes"
        assert CategoryRegistry(categories.default_path,categories.user_path).get("eyes").name=="Renamed Eyes"
        assert not workspace._category_name_dirty
    finally:
        workspace.close(); app.processEvents()


def test_duplicate_tag_merge_dialog_requires_survivor_and_every_conflict(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from core import TagIdentityMergeService
    from qt_app.category_workspace import TagIdentityMergeDialog

    app=QApplication.instance() or QApplication([])
    categories,tags,_patterns=_workspace(tmp_path)
    survivor=tags.find("blue eyes")
    donor=tags.add_known_tag("azure eyes",category="hair")
    survivor.properties["meaning"]="blue"
    donor.properties["meaning"]="azure"
    tags.save()
    service=TagIdentityMergeService(tags,categories)
    dialog=TagIdentityMergeDialog((survivor,donor),service)
    dialog.show(); app.processEvents()
    try:
        assert not dialog.merge_button.isEnabled()
        dialog.survivor.setCurrentIndex(dialog.survivor.findData(survivor.id)); app.processEvents()
        assert dialog._plan is not None
        assert {"category","property:meaning"}==set(dialog._resolution_boxes)
        assert not dialog.merge_button.isEnabled()
        assert survivor.id in dialog.scope_details.toPlainText()
        assert donor.id in dialog.scope_details.toPlainText()
        assert "Searchable alternate names added" in dialog.scope_details.toPlainText()
        assert "the survivor name does not change" in dialog.scope_details.toPlainText()
        assert dialog.survivor.currentText()==survivor.display
        assert survivor.id not in dialog.survivor.currentText()
        first=next(iter(dialog._resolution_boxes.values()))
        first.setCurrentIndex(1); app.processEvents()
        assert not dialog.merge_button.isEnabled()
        for box in dialog._resolution_boxes.values():
            box.setCurrentIndex(1)
        app.processEvents()
        assert dialog.merge_button.isEnabled()
        assert set(dialog.resolutions())=={"category","property:meaning"}
        assert "No image" in next(
            label.text() for label in dialog.findChildren(type(dialog.preview))
            if "No image" in label.text()
        )
    finally:
        dialog.close(); app.processEvents()


def test_duplicate_tag_merge_has_actions_and_chip_menu_parity_and_saves(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication,QDialog,QMenu
    import qt_app.category_workspace as category_workspace
    from qt_app.category_workspace import CategoryWorkspace

    class ImmediatePool:
        @staticmethod
        def start(task):task.run()

    app=QApplication.instance() or QApplication([])
    categories,tags,patterns=_workspace(tmp_path)
    survivor=tags.find("blue eyes")
    donor=tags.add_known_tag("azure eyes",category="eyes")
    tags.save()
    workspace=CategoryWorkspace(
        tags,categories,patterns,image_index_provider=lambda:None,pool=ImmediatePool(),
    )
    matching_handoffs=[]
    routine_changes=[]
    workspace.update_matching_images_requested.connect(
        matching_handoffs.append
    )
    workspace.routine_change_saved.connect(routine_changes.append)
    workspace.show(); app.processEvents()
    try:
        workspace.selected_key=("category","eyes")
        workspace._show_details(workspace.selected_key,refresh_examples=False)
        workspace.membership_chips.select_values((survivor.display,donor.display))
        app.processEvents()

        actions_menu=QMenu()
        workspace._fill_actions_menu(actions_menu)
        action=next(
            item for item in actions_menu.actions()
            if item.text()=="Merge Duplicate Tags\u2026"
        )
        assert action.isEnabled()

        chip_menu=workspace.membership_chips._chips[0].manage_actions_menu()
        chip_action=next(
            item for item in chip_menu.actions()
            if item.text()=="Merge Duplicate Tags\u2026"
        )
        assert chip_action.isEnabled()
        assert chip_action.toolTip()==action.toolTip()

        def accept_merge(dialog):
            dialog.survivor.setCurrentIndex(dialog.survivor.findData(survivor.id))
            assert dialog.merge_button.isEnabled()
            return QDialog.Accepted

        monkeypatch.setattr(category_workspace.TagIdentityMergeDialog,"exec",accept_merge)
        workspace._merge_selected_membership_tags(); app.processEvents()
        assert donor.id not in tags.tags
        assert tags.resolve_tag_id(donor.id)==survivor.id
        assert tags.find(donor.display).id==survivor.id
        assert workspace.selected_key==("category","eyes")
        assert workspace.membership_chips.selected_values()==(survivor.display,)
        assert donor.display not in tuple(
            chip.value for chip in workspace.membership_chips._chips
        )
        assert "Image data was not rewritten" in workspace.status.text()
        assert workspace.matching_images_button.isVisible()
        workspace.matching_images_button.click(); app.processEvents()
        assert matching_handoffs
        assert set(matching_handoffs[0]["stable_ids"])=={
            survivor.id,donor.id,
        }
        assert donor.display in matching_handoffs[0]["source_names"]
        assert routine_changes[-1]["kind"]=="tag_identity_merge"
        classification=routine_changes[-1]["classification"]
        assert classification.matching_images_pending
        assert set(classification.affected_tag_ids)=={survivor.id,donor.id}
        assert donor.display in classification.source_names
        assert "Update Matching Images" in workspace.status.text()
    finally:
        workspace.close(); app.processEvents()


def test_duplicate_tag_merge_async_refreshes_category_and_removes_donor(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication,QDialog
    from core import CharacterDatabase
    import qt_app.category_workspace as category_workspace
    from qt_app.category_workspace import CategoryWorkspace

    app=QApplication.instance() or QApplication([])
    categories,tags,patterns=_workspace(tmp_path)
    survivor=tags.add_known_tag(
        "uzaki-chan wants to hang out (series)",category="eyes",
    )
    donor=tags.add_known_tag("uzaki-chan wa asobitai!",category="eyes")
    tags.save()
    workspace=CategoryWorkspace(
        tags,categories,patterns,characters=CharacterDatabase(tags.path.parent),
        image_index_provider=lambda:None,
    )
    workspace.show(); app.processEvents()
    try:
        workspace.search.setText("uzaki")
        workspace.selected_key=("category","eyes")
        workspace._show_details(workspace.selected_key,refresh_examples=False)
        workspace.membership_chips.select_values((survivor.display,donor.display))

        def accept_merge(dialog):
            dialog.survivor.setCurrentIndex(
                dialog.survivor.findData(survivor.id)
            )
            assert dialog.merge_button.isEnabled()
            return QDialog.Accepted

        monkeypatch.setattr(
            category_workspace.TagIdentityMergeDialog,"exec",accept_merge,
        )
        workspace._merge_selected_membership_tags()
        deadline=time.perf_counter()+10
        while (
            workspace._automatic_save_task is not None
            and time.perf_counter()<deadline
        ):
            app.processEvents()
            QTest.qWait(20)

        assert workspace._automatic_save_task is None
        assert donor.id not in tags.tags
        assert tags.resolve_tag_id(donor.id)==survivor.id
        assert workspace.selected_key==("category","eyes")
        assert workspace.membership_chips.selected_values()==(survivor.display,)
        assert tuple(chip.value for chip in workspace.membership_chips._chips)==(
            survivor.display,
        )
        assert "Saved duplicate merge into" in workspace.status.text()
    finally:
        workspace.close(); app.processEvents()


def test_duplicate_tag_merge_discloses_verified_save_when_view_refresh_fails(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from types import SimpleNamespace
    from PySide6.QtWidgets import QApplication
    from core import TagIdentityMergeService
    from qt_app.category_workspace import CategoryWorkspace

    app=QApplication.instance() or QApplication([])
    categories,tags,patterns=_workspace(tmp_path)
    survivor=tags.find("blue eyes")
    donor=tags.add_known_tag("azure eyes",category="eyes")
    tags.save()
    TagIdentityMergeService(tags,categories).apply(
        survivor.id,(donor.id,),resolutions={},
    )
    workspace=CategoryWorkspace(
        tags,categories,patterns,image_index_provider=lambda:None,
    )
    saved=[]
    workspace.workspace_saved.connect(lambda:saved.append(True))
    workspace._automatic_save_task=SimpleNamespace(
        survivor_id=survivor.id,
        donor_ids=(donor.id,),
        return_key=("category","eyes"),
        matching_scope={"stable_ids":(survivor.id,donor.id)},
    )

    def fail_refresh():
        raise OSError("synthetic presentation reload failure")

    monkeypatch.setattr(patterns,"load",fail_refresh)
    try:
        workspace._tag_merge_complete(None)

        assert workspace._automatic_save_task is None
        assert saved==[True]
        assert "was saved and verified" in workspace.status.text()
        assert "could not refresh" in workspace.status.text()
        assert not workspace.matching_images_button.isHidden()
    finally:
        workspace.close(); app.processEvents()


def test_duplicate_tag_merge_failure_explains_unchanged_selected_identities(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from types import SimpleNamespace
    from PySide6.QtWidgets import QApplication
    from qt_app.category_workspace import CategoryWorkspace

    app=QApplication.instance() or QApplication([])
    categories,tags,patterns=_workspace(tmp_path)
    workspace=CategoryWorkspace(
        tags,categories,patterns,image_index_provider=lambda:None,
    )
    workspace.selected_key=("category","eyes")
    workspace._show_details(workspace.selected_key,refresh_examples=False)
    workspace._automatic_save_task=SimpleNamespace()
    try:
        workspace._tag_merge_failed(
            "A referenced SDXL Tag is no longer available: example",
        )

        assert "Duplicate merge was not saved" in workspace.status.text()
        assert "both selected identities correctly remain unchanged" in workspace.status.text()
        assert "System Knowledge issue" in workspace.status.text()
        assert "storage problem" not in workspace.status.text()
    finally:
        workspace.close(); app.processEvents()
