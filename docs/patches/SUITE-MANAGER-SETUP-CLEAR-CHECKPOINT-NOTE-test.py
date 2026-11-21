from core.annotation import GenerationResource
from core.generation_planning import GenerationPlan
from core.generation_recipes import preview_recipe


def test_legacy_resource_clear_preview_explains_retained_checkpoint():
    lora = GenerationResource(id="eyes", role="lora", name="eyes.safetensors",
                              hashes={"sha256": "c" * 64})
    current = GenerationPlan.create(None).revise({
        "model": "base.safetensors", "model_hash": "a" * 64, "resources": [lora.to_dict()],
    })
    recipe = {"schema_version": 2, "name": "Clear components", "resources": [], "settings": {}}
    result = preview_recipe(recipe, current)
    assert "The separately selected checkpoint stays selected." in " ".join(result["notes"])
    assert result["plan"].request.model == current.request.model
    assert not result["plan"].request.resources
    assert current.request.resources

    replacement = {**recipe, "settings": {"model": "other.safetensors", "model_hash": "b" * 64}}
    result = preview_recipe(replacement, current)
    assert "stays selected" not in " ".join(result["notes"])
    assert result["plan"].request.model == "other.safetensors"
