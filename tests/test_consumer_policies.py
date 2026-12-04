from __future__ import annotations

import json
import time
from pathlib import Path

import pytest

from core.consumer_policies import (
    COMPATIBILITY_TERM,
    CONSUMER_DEFAULT,
    CONSUMER_IDS,
    CURRENT_RELATIONSHIP_KINDS,
    EXACT_RELATIONSHIP,
    EXACT_TAG,
    EXCLUDE_FROM_CONSUMER,
    IMAGE_IDENTIFICATION,
    OPT_IN_FACT_EXPANSION,
    RELATIONSHIP_KIND,
    SEARCH_ORGANIZATION,
    SUGGEST_FOR_REVIEW,
    ConsumerPolicyRecord,
    ConsumerPolicyResolver,
    ConsumerPolicyStore,
    apply_consumer_policy_migration,
    build_consumer_policy_migration_plan,
    consumer_policy_record_id,
    recover_interrupted_consumer_policy_writes,
)


ROOT=Path(__file__).resolve().parents[1]


def _write_store(path,layer,records,**extras):
    path.write_text(json.dumps({
        **extras,
        "schema_version":1,"policy_version":1,"layer":layer,
        "policies":[record.to_dict() for record in records],
    },ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    return ConsumerPolicyStore(path,expected_layer=layer)


def _record(selector_type,selector_id,consumer,mode,*,layer="default",disabled=False,conditions=(),extras=None):
    return ConsumerPolicyRecord(
        id=consumer_policy_record_id(selector_type,selector_id,consumer,dict(conditions)),
        selector_type=selector_type,selector_id=selector_id,consumer=consumer,
        mode=mode,explanation="Reviewed test decision.",layer=layer,
        reviewed=True,disabled=disabled,conditions=tuple(conditions),extras=extras or {},
    )


def test_shipped_policy_covers_every_kind_consumer_and_compatibility_subject():
    store=ConsumerPolicyStore(
        ROOT/"data"/"defaults"/"consumer_policies.json",expected_layer="default",
    )
    kind_records=[record for record in store.records if record.selector_type==RELATIONSHIP_KIND]
    compatibility=[record for record in store.records if record.selector_type in {EXACT_TAG,COMPATIBILITY_TERM}]
    relationship_exceptions=[
        record for record in store.records
        if record.selector_type==EXACT_RELATIONSHIP
    ]

    assert len(store.records)==260
    assert {(record.selector_id,record.consumer) for record in kind_records}=={
        (kind,consumer) for kind in CURRENT_RELATIONSHIP_KINDS for consumer in CONSUMER_IDS
    }
    assert len(compatibility)==(15+11)*len(CONSUMER_IDS)+1
    assert len({(record.selector_type,record.selector_id) for record in compatibility})==27
    bangs=[
        record for record in compatibility
        if record.selector_type==EXACT_TAG and record.selector_id=="foundation_bangs"
    ]
    assert [(record.consumer,record.mode) for record in bangs]==[
        (IMAGE_IDENTIFICATION,EXCLUDE_FROM_CONSUMER),
    ]
    assert {
        (record.selector_id,record.consumer,record.mode)
        for record in relationship_exceptions
    }=={
        (
            "tag_specificity.a4a47094d317b1ec106e",
            IMAGE_IDENTIFICATION,
            EXCLUDE_FROM_CONSUMER,
        ),
        (
            "tag_specificity.30c35117bf4152a8b8de",
            IMAGE_IDENTIFICATION,
            EXCLUDE_FROM_CONSUMER,
        ),
        (
            "tag_specificity.69093766cd023f3316a7",
            IMAGE_IDENTIFICATION,
            EXCLUDE_FROM_CONSUMER,
        ),
        (
            "tag_specificity.3fe376c2f82c1bd041c4",
            IMAGE_IDENTIFICATION,
            EXCLUDE_FROM_CONSUMER,
        ),
        (
            "tag_specificity.1a6773c072e6ba31f5aa",
            IMAGE_IDENTIFICATION,
            EXCLUDE_FROM_CONSUMER,
        ),
        (
            "tag_specificity.89f5b4ff33fc56089e40",
            IMAGE_IDENTIFICATION,
            EXCLUDE_FROM_CONSUMER,
        ),
        (
            "tag_specificity.cff172bb46ef267de736",
            IMAGE_IDENTIFICATION,
            EXCLUDE_FROM_CONSUMER,
        ),
    }
    matrix=json.loads((ROOT/"tools"/"km05-consumer-applicability-matrix.json").read_text(encoding="utf-8"))
    expected={
        (row["kind"],consumer):decision["mode"]
        for row in matrix["relationship_defaults"]
        for consumer,decision in row["applicability"].items()
    }
    resolver=ConsumerPolicyResolver((store,))
    assert {
        (kind,consumer):resolver.resolve(
            consumer,relationship_kind=kind,
        ).mode
        for kind in CURRENT_RELATIONSHIP_KINDS for consumer in CONSUMER_IDS
    }==expected
    bangs_suggestion=resolver.resolve(
        IMAGE_IDENTIFICATION,
        tag_id="foundation_bangs",
        relationship_kind="specificity",
    )
    assert bangs_suggestion.selector_type==EXACT_TAG
    assert bangs_suggestion.mode==EXCLUDE_FROM_CONSUMER
    assert resolver.resolve(
        SEARCH_ORGANIZATION,
        tag_id="foundation_bangs",
        relationship_kind="specificity",
    ).selector_type==RELATIONSHIP_KIND
    for relationship_id in (
        "tag_specificity.a4a47094d317b1ec106e",
        "tag_specificity.30c35117bf4152a8b8de",
        "tag_specificity.69093766cd023f3316a7",
        "tag_specificity.3fe376c2f82c1bd041c4",
        "tag_specificity.1a6773c072e6ba31f5aa",
        "tag_specificity.89f5b4ff33fc56089e40",
        "tag_specificity.cff172bb46ef267de736",
    ):
        image_decision=resolver.resolve(
            IMAGE_IDENTIFICATION,
            relationship_id=relationship_id,
            relationship_kind="specificity",
        )
        assert image_decision.selector_type==EXACT_RELATIONSHIP
        assert image_decision.mode==EXCLUDE_FROM_CONSUMER
        assert resolver.resolve(
            SEARCH_ORGANIZATION,
            relationship_id=relationship_id,
            relationship_kind="specificity",
        ).selector_type==RELATIONSHIP_KIND


def test_resolver_applies_precedence_layer_conditions_and_terminal_disable(tmp_path):
    defaults=_write_store(tmp_path/"defaults.json","default",(
        _record(CONSUMER_DEFAULT,IMAGE_IDENTIFICATION,IMAGE_IDENTIFICATION,EXCLUDE_FROM_CONSUMER),
        _record(RELATIONSHIP_KIND,"specificity",IMAGE_IDENTIFICATION,OPT_IN_FACT_EXPANSION),
    ))
    users=_write_store(tmp_path/"user.json","user",(
        _record(EXACT_TAG,"tag:shirt",IMAGE_IDENTIFICATION,SUGGEST_FOR_REVIEW,layer="user"),
        _record(EXACT_RELATIONSHIP,"rel:one",IMAGE_IDENTIFICATION,OPT_IN_FACT_EXPANSION,layer="user",conditions=(("scope","image"),)),
    ))
    resolver=ConsumerPolicyResolver((defaults,users))

    exact=resolver.resolve(
        IMAGE_IDENTIFICATION,relationship_id="rel:one",tag_id="tag:shirt",
        relationship_kind="specificity",context={"scope":"image"},
    )
    assert exact.selector_type==EXACT_RELATIONSHIP
    assert exact.mode==OPT_IN_FACT_EXPANSION
    assert exact.record_id in exact.explanation_path[0]

    tag=resolver.resolve(
        IMAGE_IDENTIFICATION,relationship_id="rel:one",tag_id="tag:shirt",
        relationship_kind="specificity",context={"scope":"organization"},
    )
    assert tag.selector_type==EXACT_TAG
    assert tag.mode==SUGGEST_FOR_REVIEW

    disabled=_write_store(tmp_path/"disabled.json","user",(
        _record(EXACT_TAG,"tag:shirt",IMAGE_IDENTIFICATION,SUGGEST_FOR_REVIEW,layer="user",disabled=True),
    ))
    closed=ConsumerPolicyResolver((defaults,disabled)).resolve(
        IMAGE_IDENTIFICATION,tag_id="tag:shirt",relationship_kind="specificity",
    )
    assert closed.failed_closed
    assert closed.mode==EXCLUDE_FROM_CONSUMER
    assert closed.selector_type==EXACT_TAG
    assert "disabled" in closed.explanation.casefold()


def test_store_preserves_unknown_fields_and_future_schema_fails_closed(tmp_path):
    record=_record(
        RELATIONSHIP_KIND,"specificity",SEARCH_ORGANIZATION,"discover_related",
        extras={"future_record":{"enabled":True}},
        conditions=(("future_context",["one","two"]),),
    )
    path=tmp_path/"policies.json"
    store=_write_store(path,"default",(record,),future_root={"version":2})
    manifest=store.save_verified(backup_root=tmp_path/"backups")
    restored=ConsumerPolicyStore(path,expected_layer="default")

    assert restored.extras["future_root"]=={"version":2}
    assert restored.records[0].extras["future_record"]=={"enabled":True}
    assert dict(restored.records[0].conditions)["future_context"]==["one","two"]
    assert json.loads(manifest.read_text(encoding="utf-8"))["status"]=="complete"

    payload=json.loads(path.read_text(encoding="utf-8")); payload["schema_version"]=99
    path.write_text(json.dumps(payload),encoding="utf-8")
    future=ConsumerPolicyStore(path,expected_layer="default")
    decision=ConsumerPolicyResolver((future,)).resolve(
        SEARCH_ORGANIZATION,relationship_kind="specificity",
    )
    assert decision.failed_closed
    assert "newer consumer-policy schema" in decision.explanation
    assert ConsumerPolicyResolver((restored,)).resolve(
        "future_consumer",relationship_kind="specificity",
    ).failed_closed


def test_store_rejects_duplicate_semantic_key_and_stale_write(tmp_path):
    first=_record(RELATIONSHIP_KIND,"specificity",SEARCH_ORGANIZATION,"discover_related")
    duplicate=ConsumerPolicyRecord(
        **{**first.__dict__,"id":"different-id"},
    )
    path=tmp_path/"duplicate.json"
    path.write_text(json.dumps({
        "schema_version":1,"layer":"default",
        "policies":[first.to_dict(),duplicate.to_dict()],
    }),encoding="utf-8")
    with pytest.raises(ValueError,match="same subject"):
        ConsumerPolicyStore(path,expected_layer="default")

    good=_write_store(tmp_path/"good.json","default",(first,))
    good.path.write_text("{}",encoding="utf-8")
    with pytest.raises(RuntimeError,match="changed after preview"):
        good.save_verified()


def test_recovery_restores_only_allowlisted_policy_target(tmp_path):
    target=tmp_path/"consumer_policies.json"; target.write_text("changed",encoding="utf-8")
    root=tmp_path/"backups"; transaction=root/"txn"; transaction.mkdir(parents=True)
    (transaction/"0_consumer_policies.json").write_text("original",encoding="utf-8")
    manifest=transaction/"recovery.json"
    manifest.write_text(json.dumps({
        "status":"pending","files":[{
            "target":str(target.resolve()),"backup":"0_consumer_policies.json","existed":True,
        }],
    }),encoding="utf-8")

    recovered=recover_interrupted_consumer_policy_writes(root,allowed_targets=(target,))
    assert recovered==(manifest,)
    assert target.read_text(encoding="utf-8")=="original"
    assert json.loads(manifest.read_text(encoding="utf-8"))["status"]=="recovered_after_interruption"

    other=tmp_path/"other.json"; other.write_text("keep",encoding="utf-8")
    second=root/"unsafe"; second.mkdir(); (second/"backup.json").write_text("bad",encoding="utf-8")
    (second/"recovery.json").write_text(json.dumps({
        "status":"pending","files":[{"target":str(other.resolve()),"backup":"backup.json","existed":True}],
    }),encoding="utf-8")
    with pytest.raises(RuntimeError,match="allowlist"):
        recover_interrupted_consumer_policy_writes(root,allowed_targets=(target,))
    assert other.read_text(encoding="utf-8")=="keep"


def test_reviewed_migration_is_stale_guarded_and_touches_only_policy_target(tmp_path):
    target=tmp_path/"consumer_policies.json"
    unrelated={name:tmp_path/name for name in ("tags.json","relationships.json","image-knowledge.json","metadata.txt","raw.bin")}
    for index,path in enumerate(unrelated.values()):path.write_bytes(f"fixture-{index}".encode())
    before={name:path.read_bytes() for name,path in unrelated.items()}
    plan=build_consumer_policy_migration_plan(
        matrix_path=ROOT/"tools"/"km05-consumer-applicability-matrix.json",
        identity_review_path=ROOT/"tools"/"tag-identity-reviews"/"km04_identity_reconciliation_001.json",
        defaults_dir=ROOT/"data"/"defaults",target_path=target,
        user_path=tmp_path/"user-consumer-policies.json",
    )
    expected_shipped=json.loads(json.dumps(plan.payload))
    if (ROOT/"public-source.json").is_file():
        # Public exports deliberately omit private review timestamps.
        for policy in expected_shipped["policies"]:
            policy.pop("reviewed_at",None)
    assert ConsumerPolicyStore(
        ROOT/"data"/"defaults"/"consumer_policies.json",expected_layer="default",
    ).payload()==expected_shipped
    apply_consumer_policy_migration(
        plan,expected_plan_fingerprint=plan.plan_fingerprint,
        backup_root=tmp_path/"migration-backups",
    )
    assert ConsumerPolicyStore(target,expected_layer="default").payload()==plan.payload
    assert {name:path.read_bytes() for name,path in unrelated.items()}==before

    matrix=json.loads(
        (ROOT/"tools"/"km05-consumer-applicability-matrix.json").read_text(
            encoding="utf-8",
        )
    )
    matrix["tag_usage_exceptions"][0]["tag_id"]="missing_broad_tag"
    invalid_matrix=tmp_path/"invalid-matrix.json"
    invalid_matrix.write_text(
        json.dumps(matrix,ensure_ascii=False,indent=2)+"\n",encoding="utf-8",
    )
    with pytest.raises(ValueError,match="does not resolve to an effective Tag"):
        build_consumer_policy_migration_plan(
            matrix_path=invalid_matrix,
            identity_review_path=ROOT/"tools"/"tag-identity-reviews"/"km04_identity_reconciliation_001.json",
            defaults_dir=ROOT/"data"/"defaults",
            target_path=tmp_path/"invalid.json",
        )

    relationship_matrix=json.loads(
        (ROOT/"tools"/"km05-consumer-applicability-matrix.json").read_text(
            encoding="utf-8",
        )
    )
    relationship_matrix["relationship_usage_exceptions"][0][
        "relationship_id"
    ]="missing_relationship"
    invalid_relationship_matrix=tmp_path/"invalid-relationship-matrix.json"
    invalid_relationship_matrix.write_text(
        json.dumps(relationship_matrix,ensure_ascii=False,indent=2)+"\n",
        encoding="utf-8",
    )
    with pytest.raises(ValueError,match="does not resolve to an effective relationship"):
        build_consumer_policy_migration_plan(
            matrix_path=invalid_relationship_matrix,
            identity_review_path=ROOT/"tools"/"tag-identity-reviews"/"km04_identity_reconciliation_001.json",
            defaults_dir=ROOT/"data"/"defaults",
            target_path=tmp_path/"invalid-relationship.json",
        )

    stale=build_consumer_policy_migration_plan(
        matrix_path=ROOT/"tools"/"km05-consumer-applicability-matrix.json",
        identity_review_path=ROOT/"tools"/"tag-identity-reviews"/"km04_identity_reconciliation_001.json",
        defaults_dir=ROOT/"data"/"defaults",target_path=tmp_path/"stale.json",
    )
    stale.target_path.write_text("{}",encoding="utf-8")
    with pytest.raises(RuntimeError,match="source changed"):
        apply_consumer_policy_migration(
            stale,expected_plan_fingerprint=stale.plan_fingerprint,
            backup_root=tmp_path/"stale-backups",
        )


def test_twenty_thousand_exact_policies_resolve_from_bounded_index(tmp_path):
    path=tmp_path/"large.json"
    store=ConsumerPolicyStore(path,expected_layer="user")
    records=tuple(
        _record(
            EXACT_TAG,f"tag:{index:05d}",SEARCH_ORGANIZATION,
            "canonicalize_identity",layer="user",
        )
        for index in range(20_000)
    )
    started=time.perf_counter(); store.replace(records); resolver=ConsumerPolicyResolver((store,))
    decision=resolver.resolve(SEARCH_ORGANIZATION,tag_id="tag:19999")
    elapsed=time.perf_counter()-started
    assert decision.selector_type==EXACT_TAG
    assert decision.mode=="canonicalize_identity"
    assert elapsed<2.0
