from __future__ import annotations

import json
import time

from core.category_base_discovery import CategoryBaseDiscoveryService
from core.category_registry import CategoryRecord,CategoryRegistry
from core.default_sync import load_effective_tag_defaults
from core.paths import DEFAULTS_DIR
from core.relationship_store import RelationshipStore
from core.tag_alias_relationships import publish_tag_alias_storage_authority
from core.tag_database import TagDatabase,TagRecord


def _write(path,payload):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(payload),encoding="utf-8")


def _state(tmp_path):
    defaults=tmp_path/"defaults"; user=tmp_path/"user"
    _write(defaults/"categories.json",{
        "schema_version":2,
        "categories":[
            {"id":"root","name":"Root"},
            {"id":"hair","name":"Hair","parent_id":"root"},
            {"id":"animal","name":"Animal","parent_id":"root"},
            {"id":"bird","name":"Bird","parent_id":"animal"},
            {"id":"clothes_pull","name":"Apparel Pull","parent_id":"root"},
            {"id":"represented","name":"Represented","parent_id":"root"},
        ],
    })
    _write(defaults/"relationships.json",{
        "schema_version":1,
        "relationships":[{
            "id":"represented-base","kind":"category_base",
            "endpoints":[
                {"kind":"category","id":"represented","label":"Represented"},
                {"kind":"tag","id":"represented","label":"Represented"},
            ],
            "directed":True,"scope":"organization","reviewed":True,
            "source":"test","details":{"policy":"own"},"layer":"default",
        }],
    })
    categories=CategoryRegistry(
        defaults/"categories.json",user/"categories.json",
    )
    tags=TagDatabase(user/"tags.json")
    tags.add_known_tag("Hair",category="hair")
    tags.add_known_tag("hair ornament",category="hair")
    tags.add_known_tag("Animal",category="animal")
    tags.add_known_tag("bird wings",category="bird")
    tags.add_known_tag("clothes pull",category="clothes_pull")
    tags.add_known_tag("Represented",category="represented")
    tags.save()
    return tags,categories,defaults,user


def _service(state,**kwargs):
    tags,categories,defaults,user=state
    return CategoryBaseDiscoveryService(
        tags,categories,
        default_relationship_path=defaults/"relationships.json",
        user_relationship_path=user/"relationships.json",
        **kwargs,
    )


def test_discovery_reports_exact_candidates_without_writing(tmp_path):
    state=_state(tmp_path)
    tags,categories,defaults,user=state
    before={
        path:path.read_bytes() for path in (
            tags.path,categories.default_path,defaults/"relationships.json",
        )
    }

    report=_service(state).discover()

    by_id={item.category_id:item for item in report.candidates}
    assert set(by_id)=={"hair","animal","clothes_pull"}
    assert by_id["hair"].independently_safe
    assert by_id["hair"].match_basis=="stable_id"
    assert by_id["hair"].affected_direct_member_count==1
    assert not by_id["animal"].independently_safe
    assert by_id["animal"].descendant_category_count==1
    assert by_id["animal"].descendant_member_count==1
    assert not by_id["clothes_pull"].effective_target_unchanged
    assert not by_id["clothes_pull"].independently_safe
    assert "represented" not in by_id
    assert [item.category_id for item in report.independently_safe]==["hair"]
    assert set(item.category_id for item in report.broader_scope_required)=={
        "animal","clothes_pull",
    }
    assert all(path.read_bytes()==payload for path,payload in before.items())
    assert not (user/"relationships.json").exists()


def test_handoff_scope_keeps_exact_candidate_evidence(tmp_path):
    candidate=_service(_state(tmp_path)).discover().independently_safe[0]

    scope=candidate.handoff_scope()

    assert scope["origin"]=="category_base_discovery"
    assert scope["selected_kind"]=="category"
    assert scope["selected_id"]=="hair"
    assert scope["target_id"]=="hair"
    assert scope["evidence_label"]=="Stable ID equals Category ID"
    assert scope["affected_direct_member_count"]==1
    assert scope["descendant_category_count"]==0
    assert scope["independently_safe"]
    assert scope["effective_target_unchanged"]
    assert scope["downstream_effects"][-1].endswith("Image Knowledge.")


def test_discovery_bounds_category_scan_and_retained_candidates(tmp_path):
    state=_state(tmp_path)

    category_bounded=_service(state,max_categories=2).discover()
    candidate_bounded=_service(state,max_candidates=1).discover()

    assert category_bounded.processed_categories==2
    assert category_bounded.bounded_categories==4
    assert len(candidate_bounded.candidates)==1
    assert candidate_bounded.bounded_candidates==2


def test_discovery_keeps_ten_thousand_category_pass_bounded(tmp_path):
    state=_state(tmp_path)
    categories=state[1]
    categories.categories={
        f"bulk_{index}":CategoryRecord(
            id=f"bulk_{index}",name=f"Bulk {index:05d}",source="user",
        )
        for index in range(10_005)
    }

    started=time.perf_counter()
    report=_service(state).discover()
    elapsed=time.perf_counter()-started

    assert report.processed_categories==10_000
    assert report.bounded_categories==5
    assert report.candidates==()
    assert elapsed<3.0


def test_discovery_aggregates_deep_candidate_hierarchy_once(tmp_path):
    state=_state(tmp_path)
    tags,categories,_,_=state
    count=2_500
    categories.categories={
        f"node_{index:05d}":CategoryRecord(
            id=f"node_{index:05d}",name=f"Node {index:05d}",
            parent_id=(f"node_{index-1:05d}" if index else None),
            source="user",
        )
        for index in range(count)
    }
    tags.tags={
        category_id:TagRecord(
            id=category_id,display=record.name,category=category_id,
        )
        for category_id,record in categories.categories.items()
    }
    tags._rebuild_lookup()

    started=time.perf_counter()
    report=_service(state,max_candidates=25).discover()
    elapsed=time.perf_counter()-started

    assert report.processed_categories==count
    assert len(report.candidates)==25
    assert report.bounded_candidates==count-25
    assert report.candidates[0].descendant_category_count==count-1
    assert elapsed<3.0


def test_shipped_category_base_distribution_keeps_only_unchanged_leaf_candidates(tmp_path):
    effective=load_effective_tag_defaults(DEFAULTS_DIR)
    tags=TagDatabase(tmp_path/"tags.json")
    tags.tags={
        record.id:record
        for payload in effective.tags
        for record in (TagRecord.from_dict(dict(payload)),)
    }
    tags._rebuild_lookup()
    categories=CategoryRegistry(
        DEFAULTS_DIR/"categories.json",tmp_path/"categories.json",
    )
    relationships=tuple(
        RelationshipStore(
            DEFAULTS_DIR/"relationships.json",
        ).relationships.values()
    )
    publish_tag_alias_storage_authority(tags,relationships)
    categories.configure_category_base_authority(relationships)

    started=time.perf_counter()
    report=CategoryBaseDiscoveryService(
        tags,categories,
        default_relationship_path=DEFAULTS_DIR/"relationships.json",
        user_relationship_path=tmp_path/"relationships.json",
    ).discover()
    elapsed=time.perf_counter()-started

    assert len(report.candidates)==43
    assert len(report.independently_safe)==26
    assert len(report.broader_scope_required)==17
    assert all(
        item.effective_target_unchanged
        and item.descendant_category_count==0
        for item in report.independently_safe
    )
    assert elapsed<2.0
