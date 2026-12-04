from __future__ import annotations

import json

from core.consumer_policies import (
    CONSUMER_DEFAULT,EXACT_RELATIONSHIP,EXCLUDE_FROM_CONSUMER,RELATIONSHIP_KIND,
    SEARCH_ORGANIZATION,ConsumerPolicyRecord,ConsumerPolicyResolver,
    ConsumerPolicyStore,consumer_policy_record_id,
)
from core.consumer_policy_search import ConsumerPolicySearchService
from core.knowledge_relationships import (
    ADVISORY_ASSOCIATION,ENTAILMENT,IDENTITY_ALIAS,MODIFIER_VALUE,SPECIFICITY,
    KnowledgeRelationship,RelationshipEndpoint,
)
from core.tag_database import TagDatabase


def _policy(selector_type,selector_id,mode,*,layer="default",disabled=False):
    return ConsumerPolicyRecord(
        consumer_policy_record_id(selector_type,selector_id,SEARCH_ORGANIZATION),
        selector_type,selector_id,SEARCH_ORGANIZATION,mode,
        "Reviewed search decision.",layer=layer,reviewed=True,disabled=disabled,
    )


def _store(path,layer,records):
    path.write_text(json.dumps({
        "schema_version":1,"layer":layer,
        "policies":[record.to_dict() for record in records],
    }),encoding="utf-8")
    return ConsumerPolicyStore(path,expected_layer=layer)


def _relationship(rel_id,kind,source,target,*,directed=True,scope="organization"):
    return KnowledgeRelationship(
        rel_id,kind,(RelationshipEndpoint("tag",source.id,source.display),RelationshipEndpoint("tag",target.id,target.display)),
        directed=directed,scope=scope,reviewed=True,source="test",layer="user",
    )


def test_policy_search_deliberately_traverses_every_reviewed_discovery_path(tmp_path):
    knowledge=TagDatabase(tmp_path/"tags.json")
    records={name:knowledge.add_known_tag(name,category="objects") for name in (
        "blue shirt","shirt","clothing","blue","casual outfit",
    )}
    records["blue shirt"].aliases=["azure top"]
    records["shirt"].aliases=["upper garment"]
    knowledge._rebuild_lookup(); knowledge.save()
    relationships=(
        KnowledgeRelationship(
            "rel:alias",IDENTITY_ALIAS,(
                RelationshipEndpoint("alias_text","azure top","azure top"),
                RelationshipEndpoint("tag",records["blue shirt"].id,"blue shirt"),
            ),directed=True,scope="identity",reviewed=True,source="test",layer="user",
        ),
        _relationship("rel:broader",SPECIFICITY,records["blue shirt"],records["shirt"]),
        _relationship("rel:meaning",ENTAILMENT,records["blue shirt"],records["clothing"]),
        _relationship("rel:composition",MODIFIER_VALUE,records["blue shirt"],records["blue"]),
        _relationship("rel:advisory",ADVISORY_ASSOCIATION,records["blue shirt"],records["casual outfit"],directed=False,scope="advisory"),
    )
    defaults=_store(tmp_path/"default-policies.json","default",(
        _policy(CONSUMER_DEFAULT,SEARCH_ORGANIZATION,EXCLUDE_FROM_CONSUMER),
        *(_policy(RELATIONSHIP_KIND,kind,"canonicalize_identity" if kind==IDENTITY_ALIAS else "discover_related") for kind in (IDENTITY_ALIAS,SPECIFICITY,ENTAILMENT,MODIFIER_VALUE,ADVISORY_ASSOCIATION)),
    ))
    service=ConsumerPolicySearchService(knowledge,relationships,ConsumerPolicyResolver((defaults,)))

    matches=service.search("azure",max_depth=1)
    by_name={match.display:match for match in matches}
    assert set(by_name)=={"blue shirt","shirt","clothing","blue","casual outfit"}
    assert by_name["blue shirt"].relationship_kinds==(IDENTITY_ALIAS,)
    assert by_name["shirt"].relationship_label=="Broader"
    assert by_name["clothing"].relationship_label=="Also Means"
    assert by_name["blue"].relationship_label=="Composition"
    assert by_name["casual outfit"].relationship_label=="Usually Related"
    assert "rel:advisory" in by_name["casual outfit"].explanation
    assert "advisory" in by_name["casual outfit"].scope_label

    narrower={match.display:match for match in service.search("garment",max_depth=1)}
    assert narrower["blue shirt"].relationship_label=="Narrower"


def test_policy_search_exact_disabled_relationship_is_terminal_and_bounded(tmp_path):
    knowledge=TagDatabase(tmp_path/"tags.json")
    seed=knowledge.add_known_tag("seed",category="objects")
    targets=[knowledge.add_known_tag(f"target {index}",category="objects") for index in range(240)]
    knowledge.save()
    relationships=tuple(
        _relationship(f"rel:{index}",ADVISORY_ASSOCIATION,seed,target,directed=False,scope="advisory")
        for index,target in enumerate(targets)
    )
    defaults=_store(tmp_path/"default.json","default",(
        _policy(CONSUMER_DEFAULT,SEARCH_ORGANIZATION,EXCLUDE_FROM_CONSUMER),
        _policy(RELATIONSHIP_KIND,ADVISORY_ASSOCIATION,"discover_related"),
    ))
    users=_store(tmp_path/"user.json","user",(
        _policy(EXACT_RELATIONSHIP,"rel:0","discover_related",layer="user",disabled=True),
    ))
    service=ConsumerPolicySearchService(
        knowledge,relationships,ConsumerPolicyResolver((defaults,users)),
    )

    matches=service.search("seed",max_results=200,max_depth=99)
    assert len(matches)==200
    assert "target 0" not in {match.display for match in matches}
    assert all(len(match.relationship_ids)==1 for match in matches)
