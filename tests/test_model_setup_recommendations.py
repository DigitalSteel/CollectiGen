from core.model_setup_recommendations import recommend_model_setup
from core.model_workflow_guidance import ModelWorkflowGuidanceService


def resource(family="", *, path="", catalog_record_id="", provider=()):
    declarations = [{"role": "checkpoint", "family": family}] if family else []
    if catalog_record_id and declarations:
        declarations[0]["catalog_record_id"] = catalog_record_id
    return {"identity": {"container": {"metadata": {"modelspec.title": "Embedded claim"}}},
            "declarations": declarations,
            "locations": [{"path": path}] if path else [],
            "provider_evidence": list(provider)}


def test_folder_fallback_offers_reviewable_catalog_options_without_numeric_guess(tmp_path):
    identity = "sha256:" + "a" * 64
    folder = tmp_path / "Images" / "SDXL"
    snapshot = {"resources": {identity: resource(path=str(folder / "Main Models" / "model.safetensors"))},
                "workspace": {"family_destinations": {"Images:SDXL": str(folder)}}}
    result = recommend_model_setup(snapshot, identity, catalog=ModelWorkflowGuidanceService().catalog)
    assert result.family == "SDXL" and result.family_source == "Suggested from folder location"
    assert result.suggested_settings == {"target_model_family": "SDXL"}
    assert any(row["catalog_record_id"] == "stabilityai/sdxl-base-1.0"
               and row["source"] == "unverified family option" for row in result.catalog_choices)
    assert result.recipe_id == "" and result.companion_slots == ()
    assert result.embedded_claims["title"] == "Embedded claim"
    assert result.to_dict()["family"] == "SDXL"


def test_exact_catalog_binding_proposes_only_documented_unset_fields_and_preserves_manual_values():
    identity = "sha256:" + "b" * 64
    snapshot = {"resources": {identity: resource("Stable Diffusion XL",
        catalog_record_id="stabilityai/sdxl-base-1.0")}, "workspace": {}}
    result = recommend_model_setup(snapshot, identity, catalog=ModelWorkflowGuidanceService().catalog,
                                   current_request={"width": 768, "steps": 0, "sampler": "manual"})
    assert result.family == "SDXL" and result.family_source == "user declaration"
    assert result.recipe_id == "collectigen.swarmui.sdxl-t2i-preview-v1"
    assert result.suggested_settings["height"] == 1024
    assert "width" not in result.suggested_settings and "steps" not in result.suggested_settings
    assert {"width", "steps", "sampler"}.issubset(result.preserved_fields)
    assert "cfg_scale" not in result.suggested_settings
    assert {slot["state"] for slot in result.companion_slots} == {"not_assessed"}


def test_conflicting_declarations_and_folder_hints_do_not_select_recipe(tmp_path):
    identity = "sha256:" + "c" * 64
    record = resource("SDXL", path=str(tmp_path / "anima" / "model.safetensors"),
                      catalog_record_id="stabilityai/sdxl-base-1.0")
    record["declarations"].append({"role": "checkpoint", "family": "Flux.1"})
    snapshot = {"resources": {identity: record},
                "workspace": {"family_destinations": {"Images:Anima": str(tmp_path / "anima")}}}
    result = recommend_model_setup(snapshot, identity, catalog=ModelWorkflowGuidanceService().catalog)
    assert result.family == "" and result.suggested_settings == {}
    assert any("Conflicting" in item for item in result.blockers)
    assert result.recipe_id == ""


def test_anima_companions_remain_not_assessed_even_with_one_declared_candidate():
    main = "sha256:" + "d" * 64
    encoder = "sha256:" + "e" * 64
    snapshot = {"resources": {main: resource("Anima", catalog_record_id="circlestone-labs/anima-base-v1.0"),
                              encoder: {"declarations": [{"role": "text_encoder", "family": "Qwen3"}],
                                        "locations": []}}, "workspace": {}}
    result = recommend_model_setup(snapshot, main, catalog=ModelWorkflowGuidanceService().catalog,
                                   verified_resource_ids=(main, encoder))
    assert result.recipe_id == "" and not any(key in result.suggested_settings for key in ("steps", "cfg_scale"))
    slots = {row["slot"]: row for row in result.companion_slots}
    assert slots["text_encoder"]["state"] == "not_assessed"
    assert slots["text_encoder"]["suggested_resource_id"] == ""
    assert slots["vae"]["state"] == "missing"


def test_selected_companion_override_is_retained_without_implied_compatibility():
    main = "sha256:" + "f" * 64
    selected = "sha256:" + "1" * 64
    snapshot = {"resources": {main: resource("Anima", catalog_record_id="circlestone-labs/anima-base-v1.0"),
                              selected: {"declarations": [{"role": "vae", "family": "SDXL"}],
                                         "locations": []}}, "workspace": {}}
    result = recommend_model_setup(snapshot, main, catalog=ModelWorkflowGuidanceService().catalog,
                                   selected_companions={"vae": selected})
    vae = next(row for row in result.companion_slots if row["slot"] == "vae")
    assert vae["state"] == "selected" and vae["selected_resource_id"] == selected
    assert vae["selected_status"] == "declaration mismatch"
    assert vae["suggested_resource_id"] == ""
    assert any("Selected vae needs resolution" in item for item in result.blockers)


def test_unknown_declaration_can_use_explicit_folder_hint_without_exact_preset(tmp_path):
    identity="sha256:"+"2"*64
    record=resource("Unknown",path=str(tmp_path/"SDXL"/"model.safetensors"))
    snapshot={"resources":{identity:record},"workspace":{"family_destinations":{"Images:SDXL":str(tmp_path/"SDXL")}}}
    result=recommend_model_setup(snapshot,identity,catalog=ModelWorkflowGuidanceService().catalog)
    assert result.family=="SDXL" and result.family_source=="Suggested from folder location"
    assert result.catalog_choices and not result.recipe_id
    assert "steps" not in result.suggested_settings


def test_provider_repository_match_does_not_prove_exact_recipe_revision():
    identity="sha256:"+"3"*64
    record=resource("SDXL")
    record["provider_evidence"]=[{"provider":"hugging_face","item":{
        "repo_id":"stabilityai/sdxl-base-1.0","files":[{"sha256":"3"*64,"hash_scope":"full_file"}]}}]
    result=recommend_model_setup({"resources":{identity:record}},identity,catalog=ModelWorkflowGuidanceService().catalog)
    assert not result.recipe_id and "steps" not in result.suggested_settings


def test_same_family_in_image_and_video_roots_requires_media_resolution(tmp_path):
    identity = "sha256:" + "4" * 64
    record = resource("SDXL", path=str(tmp_path / "images" / "model.safetensors"),
                      catalog_record_id="stabilityai/sdxl-base-1.0")
    record["locations"].append({"path": str(tmp_path / "video" / "model.safetensors")})
    snapshot = {"resources": {identity: record},
                "workspace": {"family_destinations": {"Images:SDXL": str(tmp_path / "images"),
                                                       "Video:SDXL": str(tmp_path / "video")}}}
    result = recommend_model_setup(snapshot, identity, catalog=ModelWorkflowGuidanceService().catalog)
    assert any("both Images and Video" in item for item in result.blockers)
    assert result.recipe_id == ""
    assert "steps" not in result.suggested_settings
