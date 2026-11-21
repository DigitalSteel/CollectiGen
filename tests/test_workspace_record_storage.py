from __future__ import annotations

import copy
import json

import pytest

from core import CategoryRegistry, CategoryWorkspaceSession, FoundationKnowledge, TagDatabase, TagRecord
from core.paths import DEFAULTS_DIR
from core.tag_record_save import TagRecordSaveRequest, save_tag_record
from core.workspace_record_storage import (
    SHARED_EMPTY_DICT,
    SHARED_EMPTY_LIST,
    compact_staged_tag_record,
)


def _write_relationships(path):
    path.write_text(
        json.dumps({"schema_version":2,"relationships":[]})+"\n",
        encoding="utf-8",
    )


def _workspace(tmp_path):
    tmp_path.mkdir(parents=True,exist_ok=True)
    default_relationships=tmp_path/"default-relationships.json"
    user_relationships=tmp_path/"relationships.json"
    _write_relationships(default_relationships)
    _write_relationships(user_relationships)
    categories=CategoryRegistry(
        DEFAULTS_DIR/"categories.json",tmp_path/"categories.json",
    )
    tags=TagDatabase(tmp_path/"tags.json")
    edited=tags.add_known_tag("compact edited",category="uncategorized")
    untouched=tags.add_known_tag("compact untouched",category="uncategorized")
    rich=tags.add_known_tag("compact rich",category="uncategorized")
    rich.aliases=["rich alias"]
    rich.provenance=[{"source":"synthetic","nested":{"keep":[1]}}]
    rich.content_sensitivity.extras={"future":{"keep":[2]}}
    rich.ordering.extras={"future":{"keep":[3]}}
    tags.save()
    session=CategoryWorkspaceSession(
        tags,categories,
        default_relationship_path=default_relationships,
        user_relationship_path=user_relationships,
        foundation=FoundationKnowledge(
            DEFAULTS_DIR/"modifiers.json",DEFAULTS_DIR/"concepts.json",
        ),
        publish_live_authority=False,
    )
    return session,tags,categories,edited,untouched,rich


def _tag_payloads(session):
    return {
        stable_id:record.to_dict()
        for stable_id,record in session._state.tags.items()
    }


def test_preparation_compacts_empty_fields_but_keeps_authority_provenance_writable():
    records=[compact_staged_tag_record(
        TagRecord(str(index),str(index)),keep_relation_extras_mutable=True,
    ) for index in range(2)]
    first,second=records
    assert first.aliases is second.aliases is SHARED_EMPTY_LIST
    assert first.extras is second.extras is SHARED_EMPTY_DICT
    assert first.content_sensitivity.provenance is SHARED_EMPTY_LIST
    assert first.ordering.provenance is SHARED_EMPTY_LIST
    assert type(first.relation_extras) is dict
    assert first.relation_extras is not second.relation_extras
    for key in ("constraint_provenance","modifier_value_provenance","allowed_modifier_groups_provenance"):
        first.relation_extras[key]={"synthetic":"retained"}
        assert key not in second.relation_extras
        assert first.relation_extras.pop(key)=={"synthetic":"retained"}
    compact_staged_tag_record(first)
    assert first.relation_extras is SHARED_EMPTY_DICT


def test_session_releases_empty_tag_copies_before_authority_refresh(tmp_path,monkeypatch):
    original=CategoryWorkspaceSession._refresh_category_base_authority
    inspected=[]

    def inspect_before_authority(session,**kwargs):
        staged=session._state.tags
        empty=[record for record in staged.values() if not record.aliases]
        assert len(empty)>=2
        assert all(record.aliases is SHARED_EMPTY_LIST for record in empty)
        assert len({id(record.relation_extras) for record in empty})==len(empty)
        assert all(type(record.relation_extras) is dict for record in empty)
        assert all(session.live_tags.tags[record.id].aliases is not SHARED_EMPTY_LIST for record in empty)
        inspected.append(len(empty))
        return original(session,**kwargs)

    monkeypatch.setattr(CategoryWorkspaceSession,"_refresh_category_base_authority",inspect_before_authority)
    session,tags,_,_,_,rich=_workspace(tmp_path)
    assert inspected
    assert session._state.tags[rich.id].to_dict()==tags.tags[rich.id].to_dict()
    assert session._state.tags[rich.id].provenance is not tags.tags[rich.id].provenance


def test_shared_empty_containers_are_compatible_read_only_and_deepcopy_mutable():
    first=compact_staged_tag_record(TagRecord("first","First"))
    second=compact_staged_tag_record(TagRecord("second","Second"))
    assert isinstance(first.aliases,list)
    assert isinstance(first.extras,dict)
    assert first.aliases==[] and first.extras=={}
    assert first.aliases is second.aliases is SHARED_EMPTY_LIST
    assert first.extras is second.extras is SHARED_EMPTY_DICT
    assert list(first.aliases)==[] and dict(first.extras)=={}
    assert first.to_dict()==TagRecord("first","First").to_dict()

    for mutation in (
        lambda:SHARED_EMPTY_LIST.append("changed"),
        lambda:SHARED_EMPTY_LIST.extend(("changed",)),
        lambda:SHARED_EMPTY_LIST.insert(0,"changed"),
        lambda:SHARED_EMPTY_LIST.__setitem__(slice(None),["changed"]),
        lambda:SHARED_EMPTY_DICT.__setitem__("changed",True),
        lambda:SHARED_EMPTY_DICT.update({"changed":True}),
        lambda:SHARED_EMPTY_DICT.setdefault("changed",True),
    ):
        with pytest.raises(TypeError,match="read-only"):
            mutation()
    assert SHARED_EMPTY_LIST.clear() is None
    assert SHARED_EMPTY_DICT.clear() is None
    assert SHARED_EMPTY_DICT.pop("missing",17)==17
    assert first.aliases==second.aliases==[]
    assert first.extras==second.extras=={}

    assert copy.deepcopy(SHARED_EMPTY_LIST) is SHARED_EMPTY_LIST
    assert copy.deepcopy(SHARED_EMPTY_DICT) is SHARED_EMPTY_DICT
    record_clone=copy.deepcopy(first)
    assert type(record_clone.aliases) is list
    assert type(record_clone.attributes) is list
    assert type(record_clone.extras) is dict
    assert type(record_clone.relation_extras) is dict
    assert record_clone.aliases is not record_clone.attributes
    assert record_clone.extras is not record_clone.relation_extras
    assert record_clone.content_sensitivity.provenance is not record_clone.aliases
    assert record_clone.ordering.provenance is not record_clone.aliases
    assert record_clone.content_sensitivity.extras is not record_clone.extras
    assert record_clone.ordering.extras is not record_clone.extras
    record_clone.aliases.append("mutable")
    record_clone.extras["mutable"]=True
    assert record_clone.aliases==["mutable"]
    assert record_clone.extras=={"mutable":True}

    mapping_clone=copy.deepcopy({first.id:first,second.id:second})
    cloned_empty_lists=(
        mapping_clone[first.id].aliases,
        mapping_clone[first.id].attributes,
        mapping_clone[first.id].content_sensitivity.content_flags,
        mapping_clone[first.id].ordering.provenance,
        mapping_clone[second.id].aliases,
    )
    assert all(type(value) is list for value in cloned_empty_lists)
    assert len({id(value) for value in cloned_empty_lists})==len(cloned_empty_lists)
    cloned_empty_dicts=(
        mapping_clone[first.id].properties,
        mapping_clone[first.id].extras,
        mapping_clone[first.id].content_sensitivity.extras,
        mapping_clone[first.id].ordering.extras,
        mapping_clone[second.id].extras,
    )
    assert all(type(value) is dict for value in cloned_empty_dicts)
    assert len({id(value) for value in cloned_empty_dicts})==len(cloned_empty_dicts)

    cyclic={}
    cyclic["self"]=cyclic
    first.extras=cyclic
    cyclic_clone=copy.deepcopy(first)
    assert cyclic_clone.extras is not cyclic
    assert cyclic_clone.extras["self"] is cyclic_clone.extras

    shared_nonempty=["intentional alias"]
    first.aliases=shared_nonempty
    first.attributes=shared_nonempty
    aliased_clone=copy.deepcopy(first)
    assert aliased_clone.aliases is aliased_clone.attributes
    assert aliased_clone.aliases is not shared_nonempty


def test_checkpoint_thaws_only_edited_record_and_preserves_history_live_and_save(
    tmp_path,
):
    session,live_tags,categories,edited,untouched,rich=_workspace(tmp_path)
    edited_record=session._state.tags[edited.id]
    untouched_record=session._state.tags[untouched.id]
    rich_record=session._state.tags[rich.id]
    assert edited_record is not live_tags.tags[edited.id]
    assert edited_record.aliases is untouched_record.aliases is SHARED_EMPTY_LIST
    assert edited_record.extras is untouched_record.extras is SHARED_EMPTY_DICT
    assert live_tags.tags[edited.id].aliases is not SHARED_EMPTY_LIST
    assert type(rich_record.aliases) is list
    assert type(rich_record.provenance) is list
    assert type(rich_record.content_sensitivity.extras) is dict
    assert rich_record.provenance==rich.provenance
    assert rich_record.content_sensitivity.extras==rich.content_sensitivity.extras

    session._checkpoint(tags=(edited.id,))
    current=session._state.tags[edited.id]
    history=session._undo[-1].tags[edited.id]
    assert current is edited_record
    assert history is not current
    assert history.aliases is not history.attributes
    assert history.extras is not history.relation_extras
    assert type(current.aliases) is list
    assert type(current.provenance) is list
    assert type(current.ordering.provenance) is list
    assert type(current.content_sensitivity.content_flags) is list
    assert type(current.extras) is dict
    assert untouched_record.aliases is SHARED_EMPTY_LIST
    assert session._state.tags[untouched.id] is untouched_record

    current.aliases.append("edited alias")
    current.provenance.append({"source":"synthetic edit"})
    current.ordering.reviewed=True
    current.ordering.provenance.append({"source":"synthetic order"})
    current.content_sensitivity.minimum_rating="sensitive"
    current.content_sensitivity.classification_status="reviewed"
    current.content_sensitivity.content_flags.append("violence")
    current.content_sensitivity.provenance.append({"source":"synthetic rating"})
    current.extras["future"]={"nested":["kept"]}
    session._add_action({"kind":"tag","id":edited.id,"action":"synthetic"})
    edited_payload=current.to_dict()
    assert live_tags.tags[edited.id].aliases==[]

    assert session.undo()
    assert session._state.tags[edited.id].aliases==[]
    assert session._state.tags[edited.id].content_sensitivity.content_flags==[]
    assert session.redo()
    assert session._state.tags[edited.id].to_dict()==edited_payload

    session.save()
    saved=session._state.tags[edited.id]
    assert saved is not live_tags.tags[edited.id]
    assert live_tags.tags[edited.id].to_dict()==edited_payload
    assert type(live_tags.tags[edited.id].conflicts) is list
    live_empty_lists=(
        live_tags.tags[edited.id].conflicts,
        live_tags.tags[edited.id].implies,
        live_tags.tags[untouched.id].aliases,
        live_tags.tags[untouched.id].attributes,
        live_tags.tags[untouched.id].content_sensitivity.provenance,
        live_tags.tags[untouched.id].ordering.provenance,
    )
    assert len({id(value) for value in live_empty_lists})==len(live_empty_lists)
    live_empty_dicts=(
        live_tags.tags[edited.id].properties,
        live_tags.tags[edited.id].relation_extras,
        live_tags.tags[untouched.id].properties,
        live_tags.tags[untouched.id].extras,
        live_tags.tags[untouched.id].content_sensitivity.extras,
        live_tags.tags[untouched.id].ordering.extras,
    )
    assert len({id(value) for value in live_empty_dicts})==len(live_empty_dicts)
    assert saved.conflicts is SHARED_EMPTY_LIST
    assert session._state.tags[untouched.id].aliases is SHARED_EMPTY_LIST
    assert session._state.tags[untouched.id].extras is SHARED_EMPTY_DICT

    full_reload=CategoryWorkspaceSession(
        TagDatabase(live_tags.path),
        CategoryRegistry(categories.default_path,categories.user_path),
        default_relationship_path=session.default_relationship_path,
        user_relationship_path=session.user_relationship_path,
        foundation=FoundationKnowledge(
            DEFAULTS_DIR/"modifiers.json",DEFAULTS_DIR/"concepts.json",
        ),
        publish_live_authority=False,
    )
    assert _tag_payloads(session)==_tag_payloads(full_reload)


def test_verified_create_rebase_compacts_only_detached_candidate_record(tmp_path):
    session,live_tags,_,_,_,_=_workspace(tmp_path)
    created=TagRecord(
        "compact_created","Compact Created",
        allowed_modifier_groups=[],
    )
    request=TagRecordSaveRequest(
        live_tags.path,live_tags.path.read_bytes(),
        json.dumps(created.to_dict()),True,
    )
    result=save_tag_record(request)
    snapshot,candidate=session.prepare_verified_tag_rebase(
        request,result.saved_bytes,
    )
    staged=candidate._state.tags[created.id]
    assert staged.aliases is SHARED_EMPTY_LIST
    assert staged.allowed_modifier_groups is SHARED_EMPTY_LIST
    assert staged.properties is SHARED_EMPTY_DICT
    assert staged.content_sensitivity.provenance is SHARED_EMPTY_LIST
    assert staged.ordering.extras is SHARED_EMPTY_DICT
    assert live_tags.tags.get(created.id) is None
    candidate.activate_verified_tag_rebase(session,snapshot)
    assert candidate._state.tags[created.id] is staged
