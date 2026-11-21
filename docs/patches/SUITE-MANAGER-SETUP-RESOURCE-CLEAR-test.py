import pytest

from core.generation_saved_work import setup_export_payload


def test_legacy_resource_clear_is_not_silently_dropped_from_swarm_export():
    recipe = {"schema_version": 2, "name": "Clear models", "resources": [],
              "settings": {"steps": 20}}
    with pytest.raises(ValueError, match="clears model resources"):
        setup_export_payload(recipe, format="swarmui")
    assert setup_export_payload(recipe) == recipe
    assert setup_export_payload({**recipe, "settings": {}})["resources"] == []


def test_structured_empty_resource_merge_does_not_block_swarm_scalar_export():
    recipe = {"schema_version": 3, "name": "Keep models", "resources": [],
              "resource_policy": "merge_selected", "settings": {"steps": 20}}
    assert setup_export_payload(recipe, format="swarmui")["Keep models"]["param_map"] == {"steps": "20"}


def test_legacy_clear_survives_saved_export_import_and_preview(tmp_path):
    from core.annotation import GenerationResource
    from core.generation_planning import GenerationPlan
    from core.generation_recipes import load_recipe, preview_recipe
    from core.generation_saved_work import (
        export_reviewed_setup, import_selected_saved_work, review_setup_export, save_named_recipe,
    )

    recipe = {"schema_version": 2, "name": "Clear models", "resources": [], "settings": {}}
    origin = tmp_path / "origin"
    source = save_named_recipe(origin, recipe)
    original_bytes = source.read_bytes()
    exported = tmp_path / "setup.json"
    export_reviewed_setup(origin, source, exported, review_setup_export(origin, source))
    imported = load_recipe(import_selected_saved_work(tmp_path / "recipient", "recipes", exported))
    assert imported == recipe

    lora = GenerationResource(id="eyes", role="lora", name="eyes.safetensors",
        hashes={"sha256": "c" * 64}, weights={"model": 0.3, "text_encoder": 0.2})
    current = GenerationPlan.create(None).revise({"resources": [lora.to_dict()]})
    preview = preview_recipe(imported, current)
    assert not preview["plan"].request.resources
    assert current.request.resources and source.read_bytes() == original_bytes
