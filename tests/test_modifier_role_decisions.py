from __future__ import annotations

import json
import time

import pytest

from core import CategoryRegistry,FoundationKnowledge,TagDatabase
from core.knowledge_relationships import (
    MODIFIER_ROLE,
    MODIFIER_ROLE_STATE,
    ORDINARY_MODIFIER_ROLE,
    KnowledgeRelationship,
    RelationshipEndpoint,
)
from core.modifier_role_decisions import (
    CHANGE_MODIFIER_FAMILY,
    KEEP_ORDINARY,
    RETAIN_MODIFIER_ROLE,
    ModifierRoleDecisionService,
    modifier_role_relationship_id,
    modifier_role_resolutions,
)
from core.paths import DEFAULTS_DIR
from core.relationship_store import RelationshipStore,validate_relationships


def _service(tmp_path, *records):
    default_path=tmp_path/"default-relationships.json"
    default_path.write_text(
        '{"schema_version": 1, "relationships": []}\n',encoding="utf-8",
    )
    user_path=tmp_path/"relationships.json"
    user_path.write_text(
        json.dumps({
            "schema_version":2,"future_top":{"kept":True},"relationships":[],
        })+"\n",
        encoding="utf-8",
    )
    categories=CategoryRegistry(
        DEFAULTS_DIR/"categories.json",tmp_path/"categories.json",
    )
    tags=TagDatabase(tmp_path/"tags.json")
    created=[]
    for display,category,aliases in records:
        record=tags.add_known_tag(display,category=category)
        record.aliases=list(aliases)
        created.append(record)
    tags.save()
    foundation=FoundationKnowledge(
        DEFAULTS_DIR/"modifiers.json",DEFAULTS_DIR/"concepts.json",
    )
    service=ModifierRoleDecisionService(
        tags,categories,foundation,
        default_path=default_path,user_path=user_path,
    )
    return service,tags,categories,foundation,tuple(created),user_path


def test_modifier_role_validation_requires_one_reviewed_typed_decision_per_tag():
    valid=KnowledgeRelationship(
        "role.one",MODIFIER_ROLE,
        (
            RelationshipEndpoint("tag","large","large"),
            RelationshipEndpoint("category","size","Sizes"),
        ),
        details=(("decision",RETAIN_MODIFIER_ROLE),),
    )
    duplicate=KnowledgeRelationship(
        "role.two",MODIFIER_ROLE,
        (
            RelationshipEndpoint("tag","large","large"),
            RelationshipEndpoint(
                MODIFIER_ROLE_STATE,ORDINARY_MODIFIER_ROLE,"Ordinary Tag",
            ),
        ),
        details=(("decision",KEEP_ORDINARY),),
    )
    invalid=KnowledgeRelationship(
        "role.invalid",MODIFIER_ROLE,
        (
            RelationshipEndpoint("tag","wet","wet"),
            RelationshipEndpoint("category","size","Sizes"),
        ),
        reviewed=False,
        details=(("decision",KEEP_ORDINARY),),
    )

    assert not validate_relationships((valid,))
    codes={issue.code for issue in validate_relationships((valid,duplicate,invalid))}
    assert {"duplicate_modifier_role","invalid_modifier_role"} <= codes


def test_modifier_role_resolution_remains_bounded_for_twenty_thousand_tags():
    relationships=tuple(
        KnowledgeRelationship(
            f"role.{index:05d}",MODIFIER_ROLE,
            (
                RelationshipEndpoint("tag",f"tag_{index:05d}",f"Tag {index:05d}"),
                RelationshipEndpoint("category","size","Sizes"),
            ),
            details=(("decision",RETAIN_MODIFIER_ROLE),),
        )
        for index in range(20_000)
    )

    started=time.perf_counter()
    roles=modifier_role_resolutions(relationships)
    elapsed=time.perf_counter()-started

    assert len(roles)==20_000
    assert roles["tag_19999"].family_id=="size"
    assert elapsed<3.0


def test_retain_modifier_role_saves_one_typed_authority_without_changing_tags(tmp_path):
    service,tags,categories,foundation,(large,),user_path=_service(
        tmp_path,("large","effects",()),
    )
    tags_before=tags.path.read_bytes()
    candidate=service.inventory().candidates[0]

    preview=service.preview(
        large.id,candidate.fingerprint,RETAIN_MODIFIER_ROLE,family_id="size",
    )
    result=service.apply(preview,backup_root=tmp_path/"backups")

    assert preview.before_label=="Ordinary Tag with no reviewed modifier role"
    assert preview.after_label==categories.path_label("size")
    assert result.relationship_id==modifier_role_relationship_id(large.id)
    assert tags.path.read_bytes()==tags_before
    assert not categories.user_path.exists()
    stored=RelationshipStore(user_path)
    assert stored.extras["future_top"]=={"kept":True}
    relationship=stored.relationships[result.relationship_id]
    assert relationship.kind==MODIFIER_ROLE
    assert relationship.endpoints[0].id==large.id
    assert relationship.endpoints[1].kind=="category"
    assert relationship.endpoints[1].id=="size"
    assert json.loads(result.manifest_path.read_text(encoding="utf-8"))["status"]=="complete"
    roles=service.resolutions()
    modifier=foundation.modifier_for_tag(large,categories,roles)
    assert modifier is not None and modifier.group=="size"
    definitions=foundation.modifier_group_definitions(tags,categories,roles)
    assert large.id in {item.id for item in definitions["size"]}
    reviewed=service.inventory().candidates[0]
    assert reviewed.status=="reviewed_modifier"
    assert not reviewed.requires_review
    assert reviewed.decision_family_id=="size"
    assert reviewed.decision_layer=="user"
    assert reviewed.decision_source=="user_review"
    assert reviewed.decision_reviewed_at

    large.aliases.append("changed after review")
    tags.save()
    stale=service.inventory().candidates[0]
    assert stale.status=="stale_decision"
    assert stale.requires_review
    assert foundation.modifier_for_tag(
        large,categories,service.resolutions(),
    ).group=="size"


def test_keep_ordinary_and_change_family_replace_the_same_decision(tmp_path):
    service,tags,categories,foundation,(striped,),user_path=_service(
        tmp_path,("striped","striped",()),
    )
    candidate=service.inventory().candidates[0]
    ordinary=service.preview(
        striped.id,candidate.fingerprint,KEEP_ORDINARY,
    )
    first=service.apply(ordinary)

    roles=service.resolutions()
    assert foundation.modifier_for_tag(striped,categories,roles) is None
    assert all(
        striped.id not in {value.id for value in values}
        for values in foundation.modifier_group_definitions(
            tags,categories,roles,
        ).values()
    )
    reviewed=service.inventory().candidates[0]
    assert reviewed.status=="reviewed_ordinary"

    changed=service.preview(
        striped.id,reviewed.fingerprint,
        CHANGE_MODIFIER_FAMILY,family_id="modifier_color",
    )
    second=service.apply(changed)

    assert second.relationship_id==first.relationship_id
    assert len(RelationshipStore(user_path).relationships)==1
    relationship=RelationshipStore(user_path).relationships[first.relationship_id]
    assert relationship.endpoints[1].id=="modifier_color"
    assert relationship.extras["modifier_role_history"][0]["decision"]==KEEP_ORDINARY
    assert relationship.extras["modifier_role_history"][0]["reviewed_at"]
    assert relationship.extras["modifier_role_history"][0]["layer"]=="user"
    roles=service.resolutions()
    assert foundation.modifier_for_tag(
        striped,categories,roles,
    ).group=="modifier_color"
    assert service.inventory().candidates[0].status=="reviewed_modifier"


def test_modifier_role_apply_rejects_changed_candidate_and_destination(tmp_path):
    service,tags,_categories,_foundation,(large,),user_path=_service(
        tmp_path,("large","effects",()),
    )
    candidate=service.inventory().candidates[0]
    stale_candidate=service.preview(
        large.id,candidate.fingerprint,RETAIN_MODIFIER_ROLE,family_id="size",
    )
    large.aliases.append("changed after preview")
    tags.save()

    with pytest.raises(RuntimeError,match="changed after this decision was previewed"):
        service.apply(stale_candidate)
    assert not RelationshipStore(user_path).relationships

    fresh=ModifierRoleDecisionService(
        tags,service.categories,service.foundation,
        default_path=service.workspace.default_store.path,user_path=user_path,
    )
    candidate=fresh.inventory().candidates[0]
    stale_destination=fresh.preview(
        large.id,candidate.fingerprint,RETAIN_MODIFIER_ROLE,family_id="size",
    )
    competing=ModifierRoleDecisionService(
        tags,service.categories,service.foundation,
        default_path=service.workspace.default_store.path,user_path=user_path,
    )
    competing_candidate=competing.inventory().candidates[0]
    competing.apply(competing.preview(
        large.id,competing_candidate.fingerprint,KEEP_ORDINARY,
    ))

    with pytest.raises(RuntimeError,match="System Knowledge changed"):
        fresh.apply(stale_destination)


def test_modifier_role_preview_does_not_replace_an_unexpected_reserved_id(tmp_path):
    service,_tags,_categories,_foundation,(large,),_user_path=_service(
        tmp_path,("large","effects",()),
    )
    relationship_id=modifier_role_relationship_id(large.id)
    unexpected=KnowledgeRelationship(
        relationship_id,"future_relationship",
        (
            RelationshipEndpoint("tag",large.id,large.display),
            RelationshipEndpoint("tag","other","Other"),
        ),
    )
    service.workspace.user_store.replace((unexpected,))
    service.workspace.user_store.save_verified()
    service.workspace.user_store.load()
    candidate=service.inventory().candidates[0]

    with pytest.raises(ValueError,match="reserved Modifier Role relationship ID"):
        service.preview(
            large.id,candidate.fingerprint,
            RETAIN_MODIFIER_ROLE,family_id="size",
        )

    stored=service.workspace.user_store.relationships[relationship_id]
    assert stored.kind=="future_relationship"


def test_modifier_role_failed_readback_restores_disk_and_live_store(
    tmp_path,monkeypatch,
):
    service,_tags,_categories,_foundation,(large,),user_path=_service(
        tmp_path,("large","effects",()),
    )
    candidate=service.inventory().candidates[0]
    preview=service.preview(
        large.id,candidate.fingerprint,RETAIN_MODIFIER_ROLE,family_id="size",
    )
    before=user_path.read_bytes()
    normal_payload=service.workspace.user_store.payload

    def corrupt_payload():
        payload=normal_payload()
        payload["relationships"]=[{"id":"broken","kind":"x","endpoints":[]}]
        return payload

    monkeypatch.setattr(service.workspace.user_store,"payload",corrupt_payload)
    with pytest.raises(ValueError):
        service.apply(preview,backup_root=tmp_path/"backups")

    assert user_path.read_bytes()==before
    assert not service.workspace.user_store.relationships
    manifest_path=next((tmp_path/"backups").glob("*/recovery.json"))
    assert json.loads(manifest_path.read_text(encoding="utf-8"))["status"]=="restored"
