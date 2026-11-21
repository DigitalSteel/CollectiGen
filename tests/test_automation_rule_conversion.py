"""Synthetic exact-byte states for a future Rules two-store conversion."""

import pytest

from core.automation_rule_conversion import RuleAuthorityPair, classify_rule_conversion
from core.automation_rule_conversion import RulePairAdmission, RuleConversionAdmissionError
from core.automation_rule_conversion import RuleConversionPlan, SyntheticRuleConversionSandbox
from core.automation_rule_conversion import plan_user_literal_merge_to_knowledge


def _literal_conversion_inputs():
    import json

    source={
        "remove":["shirt","blue"],"replace":"blue shirt",
        "intent":"training_projection",
    }
    user={
        "schema_version":1,"merge_rules":[source],
        "unknown_root":{"retain":["exact",{"future":True}]},
    }
    knowledge={
        "schema_version":11,
        "tags":[
            {"id":name,"display":name,"future_record":{"keep":name}}
            for name in ("shirt","blue","blue shirt")
        ],
        "merge_rules":[],"future_knowledge":{"keep":True},
    }
    encoded=lambda payload:(json.dumps(payload,ensure_ascii=False)+"\n").encode("utf-8")
    return RuleAuthorityPair(encoded(user),encoded(knowledge)),encoded({}),source


def test_detached_literal_conversion_retains_exact_before_and_unrelated_fields(monkeypatch):
    import json
    from pathlib import Path

    before,defaults,source=_literal_conversion_inputs()
    monkeypatch.setattr(Path,"open",lambda *_args,**_kwargs:(_ for _ in ()).throw(
        AssertionError("Detached planning must not open files"),
    ))
    plan=plan_user_literal_merge_to_knowledge(
        before,default_rules=defaults,source_index=0,selected_record=source,
        sources=("shirt","blue"),target="blue shirt",
    )
    assert plan.pair.before is before
    assert plan.destination_rule_id=="merge_blue_shirt"
    assert plan.sources==("shirt","blue")
    assert plan.pair.after==plan_user_literal_merge_to_knowledge(
        before,default_rules=defaults,source_index=0,selected_record=source,
        sources=("shirt","blue"),target="blue shirt",
    ).pair.after
    after_rules=json.loads(plan.pair.after.automation_rules)
    after_knowledge=json.loads(plan.pair.after.system_knowledge)
    assert after_rules["merge_rules"]==[]
    assert after_rules["unknown_root"]=={"retain":["exact",{"future":True}]}
    assert after_knowledge["tags"]==json.loads(before.system_knowledge)["tags"]
    assert after_knowledge["future_knowledge"]=={"keep":True}
    assert after_knowledge["merge_rules"][0]["require_review"] is False
    assert after_knowledge["merge_rules"][0]["intent"]=="training_projection"
    from core.automation_repository import combine_rule_layers
    from core.automation_rules import AutomationEngine,DEFAULT_RULES
    before_rules=combine_rule_layers(DEFAULT_RULES,{**DEFAULT_RULES,**json.loads(before.automation_rules)})
    after_rules=combine_rule_layers(DEFAULT_RULES,{**DEFAULT_RULES,**after_rules})
    saved_modern=after_knowledge["merge_rules"][0]
    after_rules["merge_rules"].append({
        "remove":saved_modern["source_tags"],"replace":saved_modern["target_tag"],
        "confidence":1.0,"requires_review":saved_modern["require_review"],
        "intent":saved_modern["intent"],"rule_id":saved_modern["id"],
    })
    for input_tags in (("shirt","blue"),("shirt",),("blue shirt",)):
        assert AutomationEngine(before_rules).project_tags(input_tags,automatic_only=True)==(
            AutomationEngine(after_rules).project_tags(input_tags,automatic_only=True)
        )


@pytest.mark.parametrize("mutation,match",(
    ("changed_source","changed"),
    ("unsupported_source","unsupported execution metadata"),
    ("missing_tag","every source and result Tag"),
    ("future_rules","unsupported schema"),
    ("future_knowledge","lifecycle requires review"),
    ("ambiguous_json","malformed or ambiguous"),
    ("duplicate_user","ambiguous duplicate"),
    ("default_shadow","hidden by another effective rule"),
    ("non_json_number","malformed or ambiguous"),
    ("non_training_intent","unsupported execution metadata"),
    ("missing_defaults","Capture the built-in Rules"),
))
def test_detached_literal_conversion_refuses_unsafe_inputs(mutation,match):
    import json

    before,defaults,source=_literal_conversion_inputs()
    rules=json.loads(before.automation_rules)
    knowledge=json.loads(before.system_knowledge)
    builtins=json.loads(defaults)
    requested=("shirt","blue")
    if mutation=="changed_source":
        source=dict(source,replace="different")
    elif mutation=="unsupported_source":
        rules["merge_rules"][0]["confidence"]=0.8
        source=rules["merge_rules"][0]
    elif mutation=="missing_tag":
        requested=("shirt","missing")
    elif mutation=="future_rules":
        rules["schema_version"]=99
    elif mutation=="future_knowledge":
        knowledge["schema_version"]=99
    elif mutation=="ambiguous_json":
        before=RuleAuthorityPair(b'{"schema_version":1,"schema_version":1}',before.system_knowledge)
    elif mutation=="duplicate_user":
        rules["merge_rules"].append(dict(source))
    elif mutation=="default_shadow":
        builtins["merge_rules"]=[dict(source)]
    elif mutation=="non_json_number":
        before=RuleAuthorityPair(b'{"schema_version":NaN}',before.system_knowledge)
    elif mutation=="non_training_intent":
        rules["merge_rules"][0]["intent"]="image_correction_review"
        source=rules["merge_rules"][0]
    elif mutation=="missing_defaults":
        defaults=None
    encoded=lambda payload:(json.dumps(payload)+"\n").encode("utf-8")
    if mutation not in {"ambiguous_json","non_json_number"}:
        before=RuleAuthorityPair(encoded(rules),encoded(knowledge))
    with pytest.raises(ValueError,match=match):
        plan_user_literal_merge_to_knowledge(
            before,default_rules=encoded(builtins) if defaults is not None else None,source_index=0,
            selected_record=source,sources=requested,target="blue shirt",
        )


def test_detached_literal_conversion_refuses_conflicting_destination():
    import json

    before,defaults,source=_literal_conversion_inputs()
    knowledge=json.loads(before.system_knowledge)
    knowledge["merge_rules"].append({
        "id":"existing","source_tags":["shirt","blue"],"target_tag":"shirt",
        "enabled":True,"require_review":False,
    })
    before=RuleAuthorityPair(before.automation_rules,json.dumps(knowledge).encode("utf-8"))
    with pytest.raises(ValueError,match="conflicts with a current projection"):
        plan_user_literal_merge_to_knowledge(
            before,default_rules=defaults,source_index=0,selected_record=source,
            sources=("shirt","blue"),target="blue shirt",
        )


def test_detached_literal_conversion_retains_enrolled_identity_and_uses_next_rule_id():
    import json
    from uuid import NAMESPACE_URL,uuid5
    from core.knowledge_lifecycle import enroll_current

    before,defaults,source=_literal_conversion_inputs()
    knowledge=json.loads(before.system_knowledge)
    uid=lambda value:str(uuid5(NAMESPACE_URL,"detached-conversion/"+value))
    ids=tuple(item["id"] for item in knowledge["tags"])
    envelope=enroll_current(
        namespace_id=uid("namespace"),enrollment_id=uid("enrollment"),
        entity_kind="tag",effective_ids=ids,
        prepared_tokens={name:uid(name) for name in ids},
    )
    knowledge["schema_version"]=12
    knowledge["knowledge_lifecycle"]=json.loads(envelope.to_bytes())
    knowledge["merge_rules"]=[{
        "id":"merge_blue_shirt","source_tags":["blue shirt","shirt"],
        "target_tag":"shirt","enabled":False,"future_rule":{"preserve":True},
    }]
    before=RuleAuthorityPair(before.automation_rules,json.dumps(knowledge).encode("utf-8"))
    plan=plan_user_literal_merge_to_knowledge(
        before,default_rules=defaults,source_index=0,selected_record=source,
        sources=("shirt","blue"),target="blue shirt",
    )
    after=json.loads(plan.pair.after.system_knowledge)
    assert plan.destination_rule_id=="merge_blue_shirt_2"
    assert after["knowledge_lifecycle"]==knowledge["knowledge_lifecycle"]
    assert after["merge_rules"][0]==knowledge["merge_rules"][0]


@pytest.mark.parametrize("current,expected,needs_resolution", (
    (RuleAuthorityPair(b"old rules", b"old knowledge"), "unchanged", False),
    (RuleAuthorityPair(b"new rules", b"new knowledge"), "committed", False),
    (RuleAuthorityPair(b"new rules", b"old knowledge"), "interrupted", True),
    (RuleAuthorityPair(b"old rules", b"new knowledge"), "interrupted", True),
    (RuleAuthorityPair(b"third-party rules", b"old knowledge"), "diverged", True),
    (RuleAuthorityPair(b"new rules", None), "diverged", True),
))
def test_exact_pair_outcomes_do_not_guess_away_partial_or_external_writes(
    current, expected, needs_resolution,
):
    before = RuleAuthorityPair(b"old rules", b"old knowledge")
    after = RuleAuthorityPair(b"new rules", b"new knowledge")
    state = classify_rule_conversion(before, after, current)
    assert state.outcome == expected
    assert state.needs_resolution is needs_resolution


def test_absent_file_and_empty_file_are_distinct():
    before = RuleAuthorityPair(None, b"old knowledge")
    after = RuleAuthorityPair(b"new rules", b"new knowledge")
    assert classify_rule_conversion(before, after, before).outcome == "unchanged"
    assert classify_rule_conversion(before, after, after).outcome == "committed"
    assert classify_rule_conversion(
        before, after, RuleAuthorityPair(b"", b"old knowledge")
    ).outcome == "diverged"


def test_unchanged_participant_does_not_create_a_false_interruption():
    before = RuleAuthorityPair(b"same rules", b"old knowledge")
    after = RuleAuthorityPair(b"same rules", b"new knowledge")
    state = classify_rule_conversion(before, after, after)
    assert state.outcome == "committed"
    assert state.automation_rules == "both"
    assert not state.needs_resolution


def test_no_op_pair_is_not_a_conversion():
    pair = RuleAuthorityPair(b"same rules", b"same knowledge")
    with pytest.raises(ValueError, match="change at least one authority"):
        classify_rule_conversion(pair, pair, pair)


def _seed_pending(admission):
    admission.pending_root.mkdir()
    (admission.pending_root / "synthetic-pending.json").write_text("{}", encoding="utf-8")


def test_exact_native_writers_hold_before_direct_or_verified_save(tmp_path):
    from core.automation_rules import AutomationRuleStore
    from core.tag_database import TagDatabase

    admission = RulePairAdmission(tmp_path)
    rules = AutomationRuleStore(admission.rules_path, rule_pair_admission=admission)
    knowledge = TagDatabase(admission.knowledge_path, rule_pair_admission=admission)
    rules.save()
    knowledge.save()
    before_rules = admission.rules_path.read_bytes()
    before_knowledge = admission.knowledge_path.read_bytes()
    _seed_pending(admission)
    for save in (rules.save, rules.save_verified, knowledge.save, knowledge.save_verified):
        with pytest.raises(RuleConversionAdmissionError, match="recovery is pending"):
            save()
    assert admission.rules_path.read_bytes() == before_rules
    assert admission.knowledge_path.read_bytes() == before_knowledge
    assert not (tmp_path / "backups").exists()


def test_bound_writer_excludes_pending_publication_and_defaults_stay_unbound(tmp_path):
    from core.automation_rules import AutomationRuleStore

    admission = RulePairAdmission(tmp_path)
    user = AutomationRuleStore(admission.rules_path, rule_pair_admission=admission)
    defaults = AutomationRuleStore(tmp_path / "defaults" / "automation_rules.json")
    with admission.admit():
        user.save_verified()
        defaults.save()
    _seed_pending(admission)
    with pytest.raises(RuleConversionAdmissionError, match="recovery is pending"):
        user.save_verified()
    defaults.save_verified()
    with pytest.raises(ValueError, match="exact user-rule path"):
        AutomationRuleStore(defaults.path, rule_pair_admission=admission)


def test_pending_namespace_fails_closed_for_unknown_or_wrong_type(tmp_path):
    admission = RulePairAdmission(tmp_path)
    admission.pending_root.mkdir()
    (admission.pending_root / "unknown.bin").write_bytes(b"unrecognized")
    with pytest.raises(RuleConversionAdmissionError, match="recovery is pending"):
        admission.assert_clear()
    with pytest.raises(RuleConversionAdmissionError, match="recovery is pending"):
        with admission.admit():
            pass
    (admission.pending_root / "unknown.bin").unlink()
    admission.pending_root.rmdir()
    admission.pending_root.write_bytes(b"not a directory")
    with pytest.raises(RuleConversionAdmissionError, match="unavailable"):
        admission.assert_clear()


def test_startup_holds_pending_before_any_recovery_or_default_sync(tmp_path, monkeypatch):
    from core import app_state

    admission = RulePairAdmission(tmp_path)
    _seed_pending(admission)
    called = []
    monkeypatch.setattr(app_state, "USER_DATA_DIR", tmp_path)
    monkeypatch.setattr(app_state, "_load_knowledge_admitted",
                        lambda _admission: called.append(True))
    with pytest.raises(RuleConversionAdmissionError, match="recovery is pending"):
        app_state._load_knowledge()
    assert called == []


def test_cached_and_retained_evaluators_refuse_new_pending_work(tmp_path, monkeypatch):
    from core import automation_repository, paths
    from core.tag_database import TagDatabase

    defaults = tmp_path / "defaults"
    defaults.mkdir()
    monkeypatch.setattr(paths, "DEFAULTS_DIR", defaults)
    monkeypatch.setattr(paths, "RELATIONSHIPS_PATH", tmp_path / "relationships.json")
    monkeypatch.setattr(paths, "USER_DATA_DIR", tmp_path)
    monkeypatch.setattr(automation_repository, "_ACTIVE_ENGINE_CACHE", None)
    admission = RulePairAdmission(tmp_path)
    knowledge = TagDatabase(admission.knowledge_path, rule_pair_admission=admission)
    engine = automation_repository.active_automation_engine(knowledge)
    assert engine is automation_repository.active_automation_engine(knowledge)
    assert engine.project_tags(["silver hair"])[0] == ["silver hair"]
    _seed_pending(admission)
    with pytest.raises(RuleConversionAdmissionError, match="recovery is pending"):
        automation_repository.active_automation_engine(knowledge)  # Warm cache also holds.
    with pytest.raises(RuleConversionAdmissionError, match="recovery is pending"):
        engine.project_tags(["silver hair"])
    with pytest.raises(RuleConversionAdmissionError, match="recovery is pending"):
        engine.is_evidence_rejected("silver hair")


@pytest.fixture
def evaluation_pair(tmp_path, monkeypatch):
    from core import automation_repository, paths
    from core.tag_database import TagDatabase

    defaults=tmp_path / "defaults"
    defaults.mkdir()
    monkeypatch.setattr(paths,"DEFAULTS_DIR",defaults)
    monkeypatch.setattr(paths,"RELATIONSHIPS_PATH",tmp_path / "relationships.json")
    monkeypatch.setattr(paths,"USER_DATA_DIR",tmp_path)
    monkeypatch.setattr(automation_repository,"_ACTIVE_ENGINE_CACHE",None)
    admission=RulePairAdmission(tmp_path)
    knowledge=TagDatabase(admission.knowledge_path,rule_pair_admission=admission)
    return automation_repository,admission,knowledge,defaults


@pytest.mark.parametrize("changed", ["reload", "lookup", "engine_knowledge", "knowledge_binding", "engine_binding"])
def test_retained_bound_engine_refuses_obsolete_native_authority(evaluation_pair, changed):
    from core.tag_database import TagDatabase
    repository, admission, knowledge, _ = evaluation_pair
    engine = repository.active_automation_engine(knowledge)
    if changed == "reload": knowledge.load()  # Same disk bytes still replace the loaded records.
    elif changed == "lookup": knowledge._rebuild_lookup()
    elif changed == "engine_knowledge":
        engine.knowledge = TagDatabase(admission.knowledge_path, rule_pair_admission=admission)
    elif changed == "knowledge_binding": knowledge.rule_pair_admission = RulePairAdmission(admission.root)
    else: engine.rule_pair_admission = None  # Removing a binding cannot bypass the retained guard.
    with pytest.raises(RuntimeError, match="Acquire a fresh evaluator"):
        engine.project_tags(["silver hair"])
    fresh = repository.active_automation_engine(knowledge)
    assert fresh is not engine
    assert fresh.knowledge is knowledge
    assert fresh.project_tags(["silver hair"])[0] == ["silver hair"]


@pytest.mark.parametrize("changed", ["reload", "identity", "binding"])
def test_active_cache_rebuilds_for_native_authority_even_with_identical_rule_bytes(evaluation_pair, changed):
    from core.tag_database import TagDatabase
    repository, admission, knowledge, _ = evaluation_pair
    old = repository.active_automation_engine(knowledge)
    assert repository.active_automation_engine(knowledge) is old
    if changed == "reload": knowledge.load()
    elif changed == "identity":
        knowledge = TagDatabase(admission.knowledge_path, rule_pair_admission=admission)
    else: knowledge.rule_pair_admission = RulePairAdmission(admission.root)
    fresh = repository.active_automation_engine(knowledge)
    assert fresh is not old
    assert fresh.knowledge is knowledge
    assert fresh.project_tags(["silver hair"])[0] == ["silver hair"]
    assert repository.active_automation_engine(knowledge) is fresh


@pytest.mark.parametrize("changed",["defaults","relationship_revision","pending","binding"])
def test_cpu_evaluation_refuses_changed_inputs_before_return(evaluation_pair,changed):
    repository,admission,knowledge,defaults=evaluation_pair
    error=RuleConversionAdmissionError if changed=="pending" else RuntimeError
    with pytest.raises(error):
        with repository._active_automation_evaluation(knowledge) as engine:
            assert engine.project_tags(["silver hair"])[0]==["silver hair"]
            if changed=="defaults":
                (defaults / "automation_rules.json").write_text("{}",encoding="utf-8")
            elif changed=="relationship_revision":
                tag=knowledge.add_known_tag("silver hair",category="appearance")
                tag.parent_id="hair"
                knowledge._rebuild_lookup()
            elif changed=="pending":
                _seed_pending(admission)
            else:
                knowledge.rule_pair_admission=RulePairAdmission(admission.root / "other")
    if changed=="pending":
        with pytest.raises(RuleConversionAdmissionError):
            with repository._active_automation_evaluation(knowledge):
                pytest.fail("Pending recovery must refuse entry")
    else:
        with admission.admit():
            pass


def test_cpu_evaluation_releases_exception_and_excludes_competing_writer(evaluation_pair):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Event

    repository,admission,knowledge,_=evaluation_pair
    started,entered=Event(),Event()
    def writer():
        started.set()
        with admission.admit():
            entered.set()
    with ThreadPoolExecutor(max_workers=1) as pool:
        with pytest.raises(ValueError,match="synthetic failure"):
            with repository._active_automation_evaluation(knowledge):
                future=pool.submit(writer)
                assert started.wait(2)
                assert not entered.wait(.05)
                raise ValueError("synthetic failure")
        future.result(timeout=5)
    assert entered.is_set()


def test_cpu_evaluation_cache_keeps_exact_pair_roots(evaluation_pair,tmp_path):
    from core.tag_database import TagDatabase

    repository,admission,knowledge,_=evaluation_pair
    other=RulePairAdmission(tmp_path / "other")
    other_knowledge=TagDatabase(other.knowledge_path,rule_pair_admission=other)
    with repository._active_automation_evaluation(knowledge) as first:
        with repository._active_automation_evaluation(other_knowledge) as second:
            assert first is not second
    _seed_pending(other)
    with repository._active_automation_evaluation(knowledge):
        pass
    with pytest.raises(RuleConversionAdmissionError):
        with repository._active_automation_evaluation(other_knowledge):
            pass


def test_unresolved_counts_share_one_admission_and_preserve_additive_totals(
    evaluation_pair,tmp_path,monkeypatch,
):
    from core import AIEvidence,ImageRecord,ImageKnowledgeCompletenessService
    from core.image_fact_decisions import ImageFindingDecisionService

    repository,admission,knowledge,_=evaluation_pair
    record=ImageRecord(tmp_path / "synthetic.png")
    record.annotation.ai_evidence=[AIEvidence(
        id="ai",kind="sdxl_tags",model_id="synthetic",
        tags=[{"tag":"silver hair","confidence":.9}],
    )]
    record.annotation.source["candidate_findings"]=[
        {"kind":"description","value":"A person wears a blue coat.","sources":["TXT caption"]},
    ]
    service=ImageKnowledgeCompletenessService(knowledge=knowledge)
    expected_counts={}
    decisions=ImageFindingDecisionService(record.annotation,knowledge=knowledge)
    expected=(
        service._unresolved_ai_findings(record,decisions,by_kind=expected_counts),
        service._unresolved_source_findings(record,by_kind=expected_counts),
    )
    original=RulePairAdmission.admit
    entries=[]
    def counted(pair):
        entries.append(pair.authority_key)
        return original(pair)
    monkeypatch.setattr(RulePairAdmission,"admit",counted)
    counts={"tag":7,"unrelated":3}
    assert service.unresolved_findings(record,by_kind=counts)==expected==(1,1)
    assert counts=={"tag":8,"description":1,"unrelated":3}
    assert expected_counts=={"tag":1,"description":1}
    assert entries==[admission.authority_key]


@pytest.mark.parametrize("changed",["defaults","pending","identity"])
def test_unresolved_late_refusal_does_not_publish_partial_counts(
    evaluation_pair,tmp_path,monkeypatch,changed,
):
    from core import ImageRecord,ImageKnowledgeCompletenessService

    _,admission,knowledge,defaults=evaluation_pair
    service=ImageKnowledgeCompletenessService(knowledge=knowledge)
    record=ImageRecord(tmp_path / "synthetic.png")
    record.annotation.source["candidate_findings"]=[
        {"kind":"description","value":"A person wears a coat.","sources":["TXT caption"]},
    ]
    original=service._unresolved_source_findings
    def changed_after_count(*args,**kwargs):
        result=original(*args,**kwargs)
        if changed=="pending":
            _seed_pending(admission)
        elif changed=="defaults":
            (defaults / "automation_rules.json").write_text("{}",encoding="utf-8")
        else:
            knowledge.add_known_tag("new identity",category="appearance")
        return result
    monkeypatch.setattr(service,"_unresolved_source_findings",changed_after_count)
    counts={"tag":7,"description":4}
    with pytest.raises(RuntimeError):
        service.unresolved_findings(record,by_kind=counts)
    assert counts=={"tag":7,"description":4}


def test_workflow_output_health_runs_after_cpu_evaluation_release(
    evaluation_pair,tmp_path,monkeypatch,
):
    from contextlib import contextmanager
    from core import ImageRecord,ImageWorkflowStateService,ImageKnowledgeHealthService
    from core import image_knowledge_completeness

    repository,_,knowledge,_=evaluation_pair
    record=ImageRecord(tmp_path / "synthetic.png")
    record.image_path.write_bytes(b"synthetic image")
    record.annotation.sdxl_tags=["solo"]
    record.save_sidecar()
    active=[False]
    leases=[]
    @contextmanager
    def tracked(knowledge):
        with repository._active_automation_evaluation(knowledge) as engine:
            assert not active[0]
            active[0]=True
            leases.append(engine)
            try:
                yield engine
            finally:
                active[0]=False
    monkeypatch.setattr(image_knowledge_completeness,"_active_automation_evaluation",tracked)
    health_calls=[]
    for name in ("assess_training_export","assess_metadata_backup"):
        original=getattr(ImageKnowledgeHealthService,name)
        def observed(self,*args,_original=original,_name=name,**kwargs):
            assert not active[0]
            health_calls.append(_name)
            return _original(self,*args,**kwargs)
        monkeypatch.setattr(ImageKnowledgeHealthService,name,observed)
    state=ImageWorkflowStateService(knowledge=knowledge).assess_record(record)
    assert state.key!="problem",state.detail
    assert len(leases)==2
    assert health_calls==["assess_training_export","assess_metadata_backup"]
    assert not active[0]


class SyntheticInterruption(BaseException):
    """Bypass ordinary Exception handling like a stopped process."""


@pytest.fixture
def sandbox(tmp_path):
    return SyntheticRuleConversionSandbox.create(
        tmp_path / "synthetic", RuleAuthorityPair(b"old rules", b"old knowledge"),
    )


def _pending_operation(sandbox):
    entries = list(sandbox.admission.pending_root.iterdir())
    assert len(entries) == 1
    return entries[0].stem


def _interrupt_commit(sandbox, monkeypatch, *, after_writes=1, after=None):
    after = after or RuleAuthorityPair(b"new rules", b"new knowledge")
    plan = RuleConversionPlan(sandbox.read_pair(), after)
    original = sandbox._replace_participant
    calls = []

    def interrupt(path, raw):
        if after_writes == 0:
            raise SyntheticInterruption()
        original(path, raw)
        calls.append(path)
        if len(calls) == after_writes:
            raise SyntheticInterruption()

    with monkeypatch.context() as patch:
        patch.setattr(sandbox, "_replace_participant", interrupt)
        with pytest.raises(SyntheticInterruption):
            sandbox.commit(plan)
    operation = _pending_operation(sandbox)
    with pytest.raises(RuleConversionAdmissionError):
        sandbox.admission.assert_clear()
    return plan, operation


def test_synthetic_command_cannot_attach_to_an_existing_profile(tmp_path):
    root = tmp_path / "already-present"
    root.mkdir()
    (root / "tags.json").write_bytes(b"untouched")
    with pytest.raises(FileExistsError):
        SyntheticRuleConversionSandbox.create(root, RuleAuthorityPair(None, None))
    with pytest.raises(RuleConversionAdmissionError, match="marker"):
        SyntheticRuleConversionSandbox(root)
    assert (root / "tags.json").read_bytes() == b"untouched"


@pytest.mark.parametrize("before,after", (
    (RuleAuthorityPair(b"old rules", b"old tags"), RuleAuthorityPair(b"new rules", b"new tags")),
    (RuleAuthorityPair(None, b"old tags"), RuleAuthorityPair(b"", b"new tags")),
    (RuleAuthorityPair(b"old rules", None), RuleAuthorityPair(b"new rules", b"")),
    (RuleAuthorityPair(b"old rules", b"old tags"), RuleAuthorityPair(None, b"new tags")),
    (RuleAuthorityPair(b"same", b"old tags"), RuleAuthorityPair(b"same", b"new tags")),
))
def test_synthetic_commit_preserves_exact_bytes_absence_and_evidence(tmp_path, before, after):
    box = SyntheticRuleConversionSandbox.create(tmp_path / "synthetic", before)
    operation = box.commit(RuleConversionPlan(before, after))
    assert box.read_pair() == after
    box.admission.assert_clear()
    assert (box.evidence_root / operation / "terminal.json").is_file()
    assert (box.evidence_root / operation / "receipt.json").is_file()
    assert SyntheticRuleConversionSandbox(box.root).read_pair() == after


@pytest.mark.parametrize("writes", (0, 1, 2))
@pytest.mark.parametrize("action", ("finish", "restore"))
def test_synthetic_restart_recovers_every_participant_boundary(sandbox, monkeypatch, writes, action):
    plan, operation = _interrupt_commit(sandbox, monkeypatch, after_writes=writes)
    restarted = SyntheticRuleConversionSandbox(sandbox.root)
    assert restarted.recover(operation, action=action) == (
        "committed" if action == "finish" else "restored"
    )
    assert restarted.read_pair() == (plan.after if action == "finish" else plan.before)
    restarted.admission.assert_clear()


def test_synthetic_stale_plan_never_publishes_pending_or_overwrites(sandbox):
    plan = RuleConversionPlan(sandbox.read_pair(), RuleAuthorityPair(b"new", b"new"))
    sandbox.admission.knowledge_path.write_bytes(b"unrelated newer knowledge")
    with pytest.raises(RuleConversionAdmissionError, match="changed"):
        sandbox.commit(plan)
    assert sandbox.read_pair().system_knowledge == b"unrelated newer knowledge"
    assert not sandbox.admission.pending_root.exists()


@pytest.mark.parametrize("action", ("finish", "restore"))
def test_synthetic_recovery_refuses_unrelated_changes_to_either_participant(sandbox, monkeypatch, action):
    _plan, operation = _interrupt_commit(sandbox, monkeypatch)
    sandbox.admission.knowledge_path.write_bytes(b"unrelated newer knowledge")
    observed = sandbox.read_pair()
    with pytest.raises(RuleConversionAdmissionError, match="diverged"):
        sandbox.recover(operation, action=action)
    assert sandbox.read_pair() == observed
    assert _pending_operation(sandbox) == operation


def test_synthetic_restore_absent_authority_after_interruption(tmp_path, monkeypatch):
    box = SyntheticRuleConversionSandbox.create(
        tmp_path / "synthetic", RuleAuthorityPair(None, b"old knowledge"),
    )
    plan, operation = _interrupt_commit(box, monkeypatch)
    box.recover(operation, action="restore")
    assert box.read_pair() == plan.before
    assert not box.admission.rules_path.exists()


def test_synthetic_recovery_direction_survives_second_interruption(sandbox, monkeypatch):
    plan, operation = _interrupt_commit(sandbox, monkeypatch, after_writes=2)
    original = sandbox._replace_participant

    def stop_after_restore(path, raw):
        original(path, raw)
        raise SyntheticInterruption()

    with monkeypatch.context() as patch:
        patch.setattr(sandbox, "_replace_participant", stop_after_restore)
        with pytest.raises(SyntheticInterruption):
            sandbox.recover(operation, action="restore")
    restarted = SyntheticRuleConversionSandbox(sandbox.root)
    with pytest.raises(RuleConversionAdmissionError, match="already chosen"):
        restarted.recover(operation, action="finish")
    restarted.recover(operation, action="restore")
    assert restarted.read_pair() == plan.before


@pytest.mark.parametrize("damage", ("snapshot", "receipt", "retained_receipt", "extra_pending", "missing_snapshot", "unknown_field"))
def test_synthetic_damaged_evidence_holds_without_writes(sandbox, monkeypatch, damage):
    import json

    _plan, operation = _interrupt_commit(sandbox, monkeypatch)
    receipt = sandbox.admission.pending_root / (operation + ".json")
    snapshot = sandbox.evidence_root / operation / "before_automation_rules.bin"
    if damage == "snapshot":
        snapshot.write_bytes(b"damaged")
    elif damage == "receipt":
        receipt.write_bytes(b'{"schema_version":1,"schema_version":1}')
    elif damage == "retained_receipt":
        (sandbox.evidence_root / operation / "receipt.json").write_bytes(b"{}")
    elif damage == "extra_pending":
        (sandbox.admission.pending_root / "unknown.bin").write_bytes(b"unknown")
    elif damage == "missing_snapshot":
        snapshot.unlink()
    else:
        payload = json.loads(receipt.read_text())
        payload["arbitrary_restore_path"] = "outside"
        receipt.write_text(json.dumps(payload))
    observed = sandbox.read_pair()
    with pytest.raises(RuleConversionAdmissionError):
        sandbox.recover(operation, action="restore")
    assert sandbox.read_pair() == observed
    assert receipt.exists()


def test_synthetic_linked_pending_and_changed_marker_hold_command(sandbox):
    from core.knowledge_write_admission import KnowledgeAdmissionError, KnowledgeWriteAdmission

    plan = RuleConversionPlan(sandbox.read_pair(), RuleAuthorityPair(b"new", b"new"))
    linked = KnowledgeWriteAdmission(sandbox.root).pending_root
    linked.mkdir()
    entry = linked / "unknown.bin"
    entry.write_bytes(b"unknown")
    with pytest.raises(KnowledgeAdmissionError):
        sandbox.commit(plan)
    entry.unlink()
    (sandbox.root / ".synthetic-rule-conversion.json").write_bytes(b"{}")
    with pytest.raises(RuleConversionAdmissionError, match="identity changed"):
        sandbox.commit(plan)
    assert sandbox.read_pair() == plan.before


def test_synthetic_terminal_write_interruption_only_allows_acknowledgment(sandbox, monkeypatch):
    from core import automation_rule_conversion as module

    plan = RuleConversionPlan(sandbox.read_pair(), RuleAuthorityPair(b"new", b"new"))
    original = module._conversion_write_json

    def interrupted(path, payload):
        original(path, payload)
        if path.name == "terminal.json":
            raise SyntheticInterruption()

    with monkeypatch.context() as patch:
        patch.setattr(module, "_conversion_write_json", interrupted)
        with pytest.raises(SyntheticInterruption):
            sandbox.commit(plan)
    operation = _pending_operation(sandbox)
    with pytest.raises(RuleConversionAdmissionError, match="finalized"):
        sandbox.recover(operation, action="restore")
    # Rejected opposite direction must not poison subsequent acknowledgment.
    sandbox.recover(operation, action="finish")
    assert sandbox.read_pair() == plan.after


def test_synthetic_plan_and_receipt_reads_are_bounded(sandbox, monkeypatch):
    from core import automation_rule_conversion as module

    with pytest.raises(ValueError, match="oversized"):
        RuleConversionPlan(sandbox.read_pair(), RuleAuthorityPair(bytearray(b"mutable"), b"new"))
    _plan, operation = _interrupt_commit(sandbox, monkeypatch)
    receipt = sandbox.admission.pending_root / (operation + ".json")
    receipt.write_bytes(b" " * (module.MAX_CONVERSION_RECEIPT_BYTES + 1))
    observed = sandbox.read_pair()
    with pytest.raises(RuleConversionAdmissionError, match="oversized"):
        sandbox.recover(operation, action="finish")
    assert sandbox.read_pair() == observed


def test_synthetic_snapshot_failure_precedes_pending_and_authority_writes(sandbox, monkeypatch):
    plan = RuleConversionPlan(sandbox.read_pair(), RuleAuthorityPair(b"new", b"new"))

    def no_space(*_):
        raise OSError("synthetic disk full")

    monkeypatch.setattr(sandbox, "_snapshot", no_space)
    with pytest.raises(OSError, match="disk full"):
        sandbox.commit(plan)
    assert sandbox.read_pair() == plan.before
    sandbox.admission.assert_clear()


def test_synthetic_participant_failure_retains_durable_recovery(sandbox, monkeypatch):
    plan = RuleConversionPlan(sandbox.read_pair(), RuleAuthorityPair(b"new", b"new"))

    def denied(*_):
        raise PermissionError("synthetic sharing violation")

    with monkeypatch.context() as patch:
        patch.setattr(sandbox, "_replace_participant", denied)
        with pytest.raises(PermissionError):
            sandbox.commit(plan)
    operation = _pending_operation(sandbox)
    assert sandbox.read_pair() == plan.before
    sandbox.recover(operation, action="restore")
    sandbox.admission.assert_clear()


def test_synthetic_external_change_between_writes_never_gets_rolled_back(sandbox, monkeypatch):
    plan = RuleConversionPlan(sandbox.read_pair(), RuleAuthorityPair(b"new", b"new"))
    original = sandbox._replace_participant

    def external_change(path, raw):
        original(path, raw)
        sandbox.admission.knowledge_path.write_bytes(b"external edit")

    monkeypatch.setattr(sandbox, "_replace_participant", external_change)
    with pytest.raises(RuleConversionAdmissionError, match="changed before publication"):
        sandbox.commit(plan)
    assert sandbox.read_pair() == RuleAuthorityPair(b"new", b"external edit")
    operation = _pending_operation(sandbox)
    with pytest.raises(RuleConversionAdmissionError, match="diverged"):
        sandbox.recover(operation, action="restore")


def test_synthetic_wrong_file_type_and_invalid_operation_do_not_follow_paths(sandbox, monkeypatch):
    from core.knowledge_write_admission import KnowledgeAdmissionError

    _plan, operation = _interrupt_commit(sandbox, monkeypatch)
    observed = sandbox.read_pair()
    with pytest.raises(RuleConversionAdmissionError, match="identity"):
        sandbox.recover("../outside", action="restore")
    receipt = sandbox.admission.pending_root / (operation + ".json")
    receipt.unlink()
    receipt.mkdir()
    with pytest.raises(KnowledgeAdmissionError, match="file type"):
        sandbox.recover(operation, action="restore")
    assert sandbox.read_pair() == observed


def test_synthetic_resolution_tampering_during_recovery_holds_next_write(sandbox, monkeypatch):
    plan, operation = _interrupt_commit(sandbox, monkeypatch, after_writes=2)
    original = sandbox._replace_participant

    def altered_resolution(path, raw):
        original(path, raw)
        (sandbox.evidence_root / operation / "resolution.json").write_bytes(b"{}")

    monkeypatch.setattr(sandbox, "_replace_participant", altered_resolution)
    with pytest.raises(RuleConversionAdmissionError, match="changed before publication"):
        sandbox.recover(operation, action="restore")
    assert sandbox.read_pair() == RuleAuthorityPair(
        plan.before.automation_rules, plan.after.system_knowledge,
    )
    assert _pending_operation(sandbox) == operation
