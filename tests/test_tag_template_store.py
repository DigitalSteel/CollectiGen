from __future__ import annotations

import json
from dataclasses import replace
from types import SimpleNamespace

import pytest

from core.automation_repository import AutomationRuleRepository
from core.tag_template_discovery import (
    TagTemplateCandidate,TagTemplateMatch,
)
from core.tag_template_expansion import (
    TAG_TEMPLATE_EXACT_EXISTING,TAG_TEMPLATE_EXCLUDED,TAG_TEMPLATE_MISSING,
    TAG_TEMPLATE_TOMBSTONED,TagTemplateExpansionItem,
    TagTemplateExpansionReport,
)
from core.tag_template_store import (
    TAG_TEMPLATE_FORMAT_VERSION,ReviewedTagTemplate,TagTemplateStoreService,
    tag_template_selection_fingerprint,
)


def _write(path,payload):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(payload,indent=2)+"\n",encoding="utf-8")


def _repository(tmp_path,*,user=None,defaults=None):
    default_path=tmp_path/"defaults"/"automation_rules.json"
    user_path=tmp_path/"user"/"automation_rules.json"
    _write(default_path,defaults or {})
    if user is not None:_write(user_path,user)
    return AutomationRuleRepository(default_path,user_path),user_path


def _report(*,white_outcome=TAG_TEMPLATE_EXCLUDED):
    match=TagTemplateMatch(
        tag_id="blue_fur",tag="blue fur",matched_name="blue fur",
        name_basis="Exact canonical name",value_id="blue",value="blue",
        category_id="fur_traits",category="Appearance → Fur",
        base_resolution="Reviewed Tag-specific Broader Tag",
        modifier_resolution="Matches existing reviewed modifier value",
    )
    candidate=TagTemplateCandidate(
        id="tag_template_candidate.0123456789abcdefabcd",
        template="{color} fur",anchor_ids=("fur",),anchor="fur",
        anchor_forms=("fur",),anchor_basis="Exact canonical name",
        modifier_family_id="modifier_color",modifier_family="Color",
        placeholder="color",token_position="prefix",
        policy_source="Reviewed Color policy",policy_fingerprint="policy-1",
        matches=(match,),
    )
    outcomes=(
        ("blue",TAG_TEMPLATE_EXACT_EXISTING,()),
        ("red",TAG_TEMPLATE_MISSING,()),
        ("white",white_outcome,("Excluded by current scope.",) if white_outcome==TAG_TEMPLATE_EXCLUDED else ()),
        ("gold",TAG_TEMPLATE_TOMBSTONED,("Deletion history reserves this identity.",)),
    )
    items=tuple(
        TagTemplateExpansionItem(
            id=f"tag_template_expansion.{value}",value_id=value,value=value,
            generated_tag=f"{value} fur",normalized_tag=f"{value} fur",
            outcome=outcome,identity_basis=(
                "One exact canonical owner" if outcome==TAG_TEMPLATE_EXACT_EXISTING
                else "No active exact identity"
            ),
            existing_tag_ids=(("blue_fur",) if value=="blue" else ()),
            existing_tags=(("blue fur",) if value=="blue" else ()),
            current_categories=(("Appearance → Fur",) if value=="blue" else ()),
            hold_reasons=reasons,
        ) for value,outcome,reasons in outcomes
    )
    return TagTemplateExpansionReport(candidate,items,len(items),0)


def test_approval_saves_one_structured_disabled_template_with_backup_and_readback(tmp_path):
    repository,user_path=_repository(
        tmp_path,user={"future_payload":{"keep":True}},
    )
    service=TagTemplateStoreService(repository)

    result=service.approve(
        _report(),reviewed_at="2026-08-26T12:00:00+00:00",
        selected_result_ids=(
            "tag_template_expansion.blue","tag_template_expansion.red",
        ),
    )

    assert result.created and not result.updated
    assert result.backup_path is not None and result.backup_path.is_dir()
    assert result.record.version==1
    assert result.record.included_value_ids==("blue","red","gold")
    assert result.record.excluded_value_ids==("white",)
    assert set(result.record.held_value_ids)=={"white","gold"}
    assert result.record.selected_result_ids==(
        "tag_template_expansion.blue","tag_template_expansion.red",
    )
    assert result.record.selection_reviewed
    assert result.record.selection_fingerprint
    assert not result.record.generation_enabled
    assert not result.record.fact_expansion_enabled

    payload=json.loads(user_path.read_text(encoding="utf-8"))
    assert payload["future_payload"]=={"keep":True}
    stored=payload["tag_templates"][0]
    assert stored["format_version"]==TAG_TEMPLATE_FORMAT_VERSION
    assert stored["anchors"]==[{
        "kind":"tag","id":"fur","label":"fur","role":"base",
    }]
    assert stored["slots"][0]["family_id"]=="modifier_color"
    assert [token["kind"] for token in stored["tokens"]]==[
        "modifier_slot","anchor",
    ]
    assert stored["generation_enabled"] is False
    assert stored["fact_expansion_enabled"] is False
    assert stored["selection"]["reviewed"] is True
    assert stored["selection"]["result_ids"]==[
        "tag_template_expansion.blue","tag_template_expansion.red",
    ]


def test_unchanged_approval_is_idempotent_and_changed_plan_versions_once(tmp_path):
    repository,user_path=_repository(tmp_path,user={})
    service=TagTemplateStoreService(repository)
    first=service.approve(_report(),reviewed_at="2026-08-26T12:00:00+00:00")
    first_bytes=user_path.read_bytes()

    unchanged=service.approve(_report(),reviewed_at="2026-08-26T13:00:00+00:00")
    assert not unchanged.created and not unchanged.updated
    assert unchanged.backup_path is None
    assert unchanged.record.version==1
    assert user_path.read_bytes()==first_bytes

    changed=service.approve(
        _report(white_outcome=TAG_TEMPLATE_MISSING),
        reviewed_at="2026-08-26T14:00:00+00:00",
    )
    assert changed.updated and not changed.created
    assert changed.record.version==2
    assert "white" in changed.record.included_value_ids
    assert changed.record.excluded_value_ids==()
    assert user_path.read_bytes()!=first_bytes


def test_changed_reviewed_result_selection_versions_without_creating_records(tmp_path):
    repository,user_path=_repository(tmp_path,user={})
    service=TagTemplateStoreService(repository)
    first=service.approve(
        _report(),selected_result_ids=("tag_template_expansion.blue",),
    )

    changed=service.approve(
        _report(),selected_result_ids=("tag_template_expansion.red",),
    )

    assert first.record.version==1
    assert changed.updated and changed.record.version==2
    assert changed.record.selected_result_ids==("tag_template_expansion.red",)
    payload=json.loads(user_path.read_text(encoding="utf-8"))
    assert payload["tag_templates"][0]["selection"]["result_ids"]==[
        "tag_template_expansion.red",
    ]
    assert "tags" not in payload and "categories" not in payload


def test_approval_rejects_unknown_or_held_result_selection_without_writing(tmp_path):
    repository,user_path=_repository(tmp_path,user={})
    before=user_path.read_bytes()
    service=TagTemplateStoreService(repository)

    with pytest.raises(ValueError,match="no longer belongs"):
        service.approve(
            _report(),selected_result_ids=("tag_template_expansion.unknown",),
        )
    with pytest.raises(ValueError,match="Held expansion results"):
        service.approve(
            _report(),selected_result_ids=("tag_template_expansion.gold",),
        )

    assert user_path.read_bytes()==before


def test_approval_preserves_record_extras_and_rejects_newer_format(tmp_path):
    repository,user_path=_repository(tmp_path,user={})
    service=TagTemplateStoreService(repository)
    service.approve(_report(),reviewed_at="2026-08-26T12:00:00+00:00")
    payload=json.loads(user_path.read_text(encoding="utf-8"))
    payload["tag_templates"][0]["future_template_field"]={"keep":True}
    payload["tag_templates"][0]["anchors"][0]["future_anchor_field"]={"keep":True}
    payload["tag_templates"][0]["slots"][0]["future_slot_field"]={"keep":True}
    payload["tag_templates"][0]["tokens"][0]["future_token_field"]={"keep":True}
    payload["tag_templates"][0]["selection"]["future_selection_field"]={"keep":True}
    _write(user_path,payload)

    repository=AutomationRuleRepository(repository.defaults.path,user_path)
    updated=TagTemplateStoreService(repository).approve(
        _report(white_outcome=TAG_TEMPLATE_MISSING),
        reviewed_at="2026-08-26T14:00:00+00:00",
    )
    assert updated.record.extras["future_template_field"]=={"keep":True}
    saved=json.loads(user_path.read_text(encoding="utf-8"))
    assert saved["tag_templates"][0]["future_template_field"]=={"keep":True}
    assert saved["tag_templates"][0]["anchors"][0]["future_anchor_field"]=={"keep":True}
    assert saved["tag_templates"][0]["slots"][0]["future_slot_field"]=={"keep":True}
    assert saved["tag_templates"][0]["tokens"][0]["future_token_field"]=={"keep":True}
    assert saved["tag_templates"][0]["selection"]["future_selection_field"]=={"keep":True}

    saved["tag_templates"][0]["format_version"]=TAG_TEMPLATE_FORMAT_VERSION+1
    _write(user_path,saved); before=user_path.read_bytes()
    repository=AutomationRuleRepository(repository.defaults.path,user_path)
    with pytest.raises(ValueError,match="newer format"):
        TagTemplateStoreService(repository).approve(_report())
    assert user_path.read_bytes()==before


def test_newer_template_structure_is_preserved_when_another_template_is_approved(
    tmp_path,
):
    future=TagTemplateStoreService.from_report(_report()).to_dict()
    future.update({
        "id":"tag_template.future_structure",
        "format_version":TAG_TEMPLATE_FORMAT_VERSION+1,
        "template":"{color} {material} future anchor",
        "generation_enabled":True,
    })
    future["anchors"].append({
        "kind":"tag","id":"future_anchor","label":"future anchor",
        "role":"component","future_anchor_role":"reviewed_component",
    })
    future["slots"].append({
        "kind":"modifier_slot","family_id":"modifier_material",
        "family_label":"Material","placeholder":"material",
        "included_value_ids":["denim"],"future_constraint":{"required":False},
    })
    future["tokens"].insert(1,{
        "kind":"modifier_slot","family_id":"modifier_material",
        "placeholder":"material","included_value_ids":["denim"],
    })
    repository,user_path=_repository(
        tmp_path,user={"tag_templates":[future]},
    )

    records=TagTemplateStoreService(repository).records_with_origin()
    assert len(records)==1 and not records[0][1].supported
    assert records[0][1].to_dict()==future

    TagTemplateStoreService(repository).approve(_report())
    saved=json.loads(user_path.read_text(encoding="utf-8"))["tag_templates"]
    saved_future=next(item for item in saved if item["id"]==future["id"])
    assert saved_future==future


def test_template_record_rejects_a_contradictory_token_plan():
    record=TagTemplateStoreService.from_report(
        _report(),reviewed_at="2026-08-26T12:00:00+00:00",
    )
    payload=json.loads(json.dumps(record.to_dict()))
    payload["tokens"][0]["family_id"]="material"

    with pytest.raises(ValueError,match="token plan contradicts"):
        ReviewedTagTemplate.from_dict(payload)


def test_template_record_rejects_a_tampered_selection_fingerprint():
    record=TagTemplateStoreService.from_report(
        _report(),reviewed_at="2026-08-26T12:00:00+00:00",
        selected_result_ids=("tag_template_expansion.blue",),
    )
    payload=json.loads(json.dumps(record.to_dict()))
    payload["selection"]["fingerprint"]="tampered"

    with pytest.raises(ValueError,match="fingerprint does not match"):
        ReviewedTagTemplate.from_dict(payload)

    assert record.selection_fingerprint==tag_template_selection_fingerprint(
        record.expansion_fingerprint,record.selected_result_ids,
    )


def test_template_record_rejects_selection_above_its_per_run_limit():
    with pytest.raises(ValueError,match="per-run limit"):
        TagTemplateStoreService.from_report(
            _report(),max_per_run=1,selected_result_ids=(
                "tag_template_expansion.blue","tag_template_expansion.red",
            ),
        )


def test_reapproval_preserves_an_existing_lower_per_run_limit(tmp_path):
    base=TagTemplateStoreService.from_report(_report(),max_per_run=1)
    repository,user_path=_repository(
        tmp_path,defaults={"tag_templates":[base.to_dict()]},user={},
    )
    service=TagTemplateStoreService(repository)
    changed=service.approve(
        _report(),selected_result_ids=("tag_template_expansion.blue",),
    )
    assert changed.record.max_per_run==1
    before=user_path.read_bytes()

    with pytest.raises(ValueError,match="per-run limit"):
        service.approve(
            _report(),selected_result_ids=(
                "tag_template_expansion.blue","tag_template_expansion.red",
            ),
        )

    assert user_path.read_bytes()==before


def test_approval_rejects_stale_automation_file_without_overwriting_external_change(tmp_path):
    repository,user_path=_repository(tmp_path,user={})
    external={"external_change":{"keep":True}}
    _write(user_path,external); before=user_path.read_bytes()

    with pytest.raises(RuntimeError,match="changed after this action opened"):
        TagTemplateStoreService(repository).approve(_report())

    assert user_path.read_bytes()==before
    assert json.loads(user_path.read_text(encoding="utf-8"))==external


def test_semantic_readback_failure_restores_exact_prior_automation_file(
    tmp_path,monkeypatch,
):
    import core.automation_repository as repository_module

    repository,user_path=_repository(
        tmp_path,user={"future_payload":{"keep":True}},
    )
    before=user_path.read_bytes()
    invalid=SimpleNamespace(
        defaults=SimpleNamespace(data={"tag_templates":[]}),
        user=SimpleNamespace(data={"tag_templates":["invalid record"]}),
    )
    monkeypatch.setattr(
        repository_module,"AutomationRuleRepository",lambda *_args,**_kwargs:invalid,
    )

    with pytest.raises(ValueError,match="not an object"):
        TagTemplateStoreService(repository).approve(_report())

    assert user_path.read_bytes()==before
    assert repository.user.data["tag_templates"]==[]


def test_repository_layers_user_template_by_stable_id(tmp_path):
    base=TagTemplateStoreService.from_report(
        _report(),reviewed_at="2026-08-26T12:00:00+00:00",
    )
    override=replace(base,version=2,reviewed_at="2026-08-26T13:00:00+00:00")
    repository,_user_path=_repository(
        tmp_path,
        defaults={"tag_templates":[base.to_dict()]},
        user={"tag_templates":[override.to_dict()]},
    )

    raw=repository.combined()["tag_templates"]
    records=TagTemplateStoreService(repository).records_with_origin()
    assert len(raw)==1 and raw[0]["version"]==2
    assert records==(("User",override),)
