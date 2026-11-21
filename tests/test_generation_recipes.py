"""Synthetic reusable setup roundtrip and source-bound input protection."""
import os

import pytest

from core.annotation import GenerationInput, GenerationRecord, GenerationResource, GenerationStage
from core import generation_recipes
from core.generation_planning import GenerationPlan
from core.generation_recipes import (load_recipe, make_image_inspired_recipe, make_manual_recipe,
    make_recipe, portable_recipe_resource, preview_recipe, render_prompt_parts, save_recipe)
from core.generation_regions import empty_region_spec


def test_load_recipe_refuses_duplicate_settings_and_can_reopen_exact_original(tmp_path):
    recipe = make_manual_recipe("Synthetic", [], settings={"steps": 24})
    path = tmp_path / "setup.json"
    save_recipe(path, recipe)
    original = path.read_bytes()
    duplicate = original.replace(b'"steps": 24', b'"steps": 24, "steps": 30')
    assert duplicate != original
    path.write_bytes(duplicate)
    with pytest.raises(ValueError, match="Duplicate"):
        load_recipe(path)
    assert path.read_bytes() == duplicate
    path.write_bytes(original)
    assert load_recipe(path) == recipe


def test_load_recipe_caps_read_if_file_grows_after_open(tmp_path, monkeypatch):
    path = tmp_path / "setup.json"
    save_recipe(path, make_manual_recipe("Synthetic", [], settings={"steps": 24}))
    original = path.read_bytes()
    limit = len(original)
    monkeypatch.setattr(generation_recipes, "MAX_BYTES", limit)
    read = os.read
    sizes = []

    def grow_then_read(fd, size):
        if not sizes:
            with path.open("ab") as writer:
                writer.write(b" " * 128)
        data = read(fd, size)
        sizes.append(len(data))
        return data

    monkeypatch.setattr(os, "read", grow_then_read)
    with pytest.raises(ValueError, match="byte limit"):
        load_recipe(path)
    assert sum(sizes) == limit + 1
    assert path.read_bytes() == original + b" " * 128


def image_plan(hash_char, *, prompt, steps, model):
    sha = hash_char * 64
    stage = GenerationStage(inputs=[GenerationInput(kind="init_image",
        reference="sha256:" + sha, strength=.4, extras={"sha256": sha})],
        extras={"image_task": "remix"}).to_dict()
    return GenerationPlan.create(None, intent="variation",
        source_identity={"collection": [{"image_sha256": sha}]}).revise({
            "model": model, "model_hash": "c" * 64, "positive_prompt": prompt,
            "width": 64, "height": 64, "steps": steps, "stages": [stage],
            "denoising_strength": .4,
            "safety_policy": {"policy_version": 1, "state": "allowed", "reviewed": True}})


@pytest.mark.parametrize("encoder_weights", (["0", ".65"], ["0"], ["0", "NaN"]))
def test_swarm_image_encoder_weights_are_copied_only_with_complete_finite_evidence(encoder_weights):
    from core.generation_metadata import parse_generation_payload

    params = {"loras": ["detail", "style"], "loraweights": [.4, -.2],
              "loratencweights": encoder_weights,
              "lorahashes": {"detail": "a" * 64, "style": "b" * 64}}
    record = parse_generation_payload({"sui_image_params": params}, source_field="Comment")
    before = record.to_dict()
    recipe, _ = make_image_inspired_recipe("From an image", record, include_model=True,
                                           include_sampling=False)
    expected = [{"model": .4}, {"model": -.2}]
    if encoder_weights == ["0", ".65"]:
        expected[0]["text_encoder"] = 0
        expected[1]["text_encoder"] = .65
    else:
        assert any(key.endswith("loratencweights") and value == encoder_weights
                   for key, value in record.extras.items())
    assert [row["weights"] for row in recipe["resources"]] == expected
    assert record.to_dict() == before


def test_manual_structured_setup_roundtrips_without_plan_defaults(tmp_path):
    parts = [{"kind": "character", "text": "blue eyes"},
             {"kind": "outfit", "text": "fur-collared winter coat"},
             {"kind": "scene", "text": "rainy street"},
             {"kind": "style", "text": "watercolor"}]
    recipe = make_manual_recipe("Image idea", parts, negative_prompt="blurry")
    assert recipe["schema_version"] == 3
    assert recipe["settings"] == {} and "resources" not in recipe
    assert render_prompt_parts(recipe["prompt_parts"]) == "blue eyes, fur-collared winter coat, rainy street, watercolor"
    path = tmp_path / "structured.json"
    save_recipe(path, recipe)
    assert load_recipe(path) == recipe
    current = GenerationPlan.create(None).revise({
        "positive_prompt": "original", "negative_prompt": "old negative",
        "model": "current.safetensors", "model_hash": "a" * 64, "steps": 27})
    kept = preview_recipe(recipe, current, include_prompts=False)["plan"]
    assert kept.request.positive_prompt == "original"
    applied = preview_recipe(recipe, current, include_prompts=True)["plan"]
    assert applied.request.positive_prompt == "blue eyes, fur-collared winter coat, rainy street, watercolor"
    assert applied.request.negative_prompt == "blurry"
    assert applied.request.model_hash == "a" * 64 and applied.request.steps == 27
    assert recipe["prompt_parts"] == parts


def test_manual_lora_only_setup_keeps_existing_checkpoint_and_companions():
    checkpoint = GenerationResource(id="base", role="checkpoint", name="base.safetensors",
        hashes={"sha256": "a" * 64}, compatibility=["SDXL"])
    vae = GenerationResource(id="vae", role="vae", name="vae.safetensors",
        hashes={"sha256": "b" * 64}, compatibility=["SDXL"])
    lora = GenerationResource(id="eyes", role="lora", name="eyes.safetensors",
        hashes={"sha256": "c" * 64}, weights={"model": .3, "text_encoder": .2})
    current = GenerationPlan.create(None).revise({"model": "base.safetensors", "model_hash": "a" * 64,
        "resources": [checkpoint.to_dict(), vae.to_dict(), lora.to_dict()]})
    stronger = GenerationResource.from_dict(lora.to_dict())
    stronger.weights = {"model": .7, "text_encoder": .5}
    recipe = make_manual_recipe("Eyes", (), resources=(portable_recipe_resource(stronger),))
    result = preview_recipe(recipe, current)
    applied = result["plan"].request
    assert applied.model_hash == "a" * 64 and applied.model == "base.safetensors"
    assert [row.role for row in applied.resources] == ["checkpoint", "vae", "lora"]
    assert applied.resources[2].weights == {"model": .7, "text_encoder": .5}
    assert any("Other request components remain" in note for note in result["notes"])


def test_manual_prompt_parts_reject_untyped_or_oversized_text():
    with pytest.raises(ValueError, match="structured prompt parts"):
        make_manual_recipe("Wrong", None)
    with pytest.raises(ValueError, match="supported purpose"):
        make_manual_recipe("Wrong", ({"kind": "guess", "text": "blue eyes"},))
    with pytest.raises(ValueError, match="bounded text"):
        make_manual_recipe("Long", ({"kind": "style", "text": "x" * 4097},))
    with pytest.raises(ValueError, match="Choose prompt text"):
        make_manual_recipe("Empty", ())


def test_legacy_flat_setup_reopens_without_structured_upgrade(tmp_path):
    saved = GenerationPlan.create(None).revise({"positive_prompt": "red, blue, (older wording)",
        "negative_prompt": "blur", "steps": 22})
    legacy = make_recipe("Older setup", saved, include_prompts=True)
    path = tmp_path / "legacy.json"
    save_recipe(path, legacy)
    original = path.read_bytes()
    loaded = load_recipe(path)
    assert loaded == legacy
    assert loaded["schema_version"] == 2
    assert "prompt_parts" not in loaded
    preview = preview_recipe(loaded, GenerationPlan.create(None), include_prompts=True)
    assert preview["plan"].request.positive_prompt == "red, blue, (older wording)"
    assert path.read_bytes() == original


def test_recipe_write_failure_leaves_destination_available_for_retry(tmp_path, monkeypatch):
    import os

    recipe = make_manual_recipe("Synthetic", [], settings={"steps": 24})
    path = tmp_path / "setup.json"

    def fail_sync(_descriptor):
        raise OSError("fixture write interrupted")

    with monkeypatch.context() as patch:
        patch.setattr(os, "fsync", fail_sync)
        with pytest.raises(OSError, match="fixture write interrupted"):
            save_recipe(path, recipe)

    assert not list(tmp_path.iterdir())
    save_recipe(path, recipe)
    assert load_recipe(path) == recipe


def test_recipe_capture_and_preview_reject_non_boolean_prompt_choice():
    saved = image_plan("a", prompt="source prompt", steps=35, model="saved.safetensors")
    current = image_plan("b", prompt="current prompt", steps=20, model="current.safetensors")
    before = current.to_dict()
    with pytest.raises(ValueError, match="explicitly whether to include prompt text"):
        make_recipe("Setup", saved, include_prompts="false")
    recipe = make_recipe("Setup", saved, include_prompts=True)
    with pytest.raises(ValueError, match="explicitly whether to include prompt text"):
        preview_recipe(recipe, current, include_prompts="false")
    assert current.to_dict() == before


def test_recipe_save_reopen_and_preview_does_not_mutate_either_source(tmp_path):
    saved = image_plan("a", prompt="saved words", steps=35, model="saved.safetensors")
    current = image_plan("b", prompt="my words", steps=20, model="current.safetensors")
    before_saved, before_current = saved.to_dict(), current.to_dict()
    recipe = make_recipe(" Synthetic setup ", saved)
    path = tmp_path / "setup.json"
    save_recipe(path, recipe)
    assert load_recipe(path)["name"] == "Synthetic setup"
    with pytest.raises(ValueError, match="new recipe filename"):
        save_recipe(path, recipe)
    result = preview_recipe(load_recipe(path), current)
    applied = result["plan"]
    assert applied.request.model == "saved.safetensors"
    assert applied.request.steps == 35
    assert applied.request.positive_prompt == "my words"
    assert applied.request.stages[0].inputs == current.request.stages[0].inputs
    assert applied.source_identity == current.source_identity
    assert any("another source" in note for note in result["notes"])
    assert saved.to_dict() == before_saved and current.to_dict() == before_current
    assert "prompts" not in load_recipe(path)
    prompts = preview_recipe(make_recipe("With prompts", saved, include_prompts=True), current, include_prompts=True)["plan"]
    assert prompts.request.positive_prompt == "saved words"


def test_prompt_only_setup_does_not_clear_current_model_resources_or_finishing():
    current = GenerationPlan.create(None).revise({
        "model": "current.safetensors", "model_hash": "a" * 64,
        "steps": 23, "positive_prompt": "current words",
        "target_context": {"output_goal": {"schema_id": "collectigen.output-goal.v1",
                                            "final_width": 512, "final_height": 512}},
    })
    source = GenerationPlan.create(None).revise({"positive_prompt": "chosen image traits"})
    recipe = make_recipe("Only chosen words", source, include_prompts=True,
                         include_model=False, include_sampling=False,
                         include_finishing=False, include_source_stages=False)
    assert "resources" not in recipe and "finishing" not in recipe and "stages" not in recipe
    applied = preview_recipe(recipe, current, include_prompts=True)["plan"]
    assert applied.request.positive_prompt == "chosen image traits"
    assert applied.request.model == current.request.model
    assert applied.request.model_hash == current.request.model_hash
    assert applied.request.steps == current.request.steps
    assert applied.target_context["output_goal"] == current.target_context["output_goal"]


def test_image_inspired_setup_omits_source_bound_stage_and_strength():
    source = image_plan("a", prompt="source image words", steps=35, model="recorded.safetensors")
    recipe = make_recipe("Reuse choices, not pixels", source, include_prompts=True,
                         include_source_stages=False)
    assert "source_binding" not in recipe and "source_settings" not in recipe
    assert "stages" not in recipe
    applied = preview_recipe(recipe, GenerationPlan.create(None), include_prompts=True)["plan"]
    assert applied.request.stages == []
    assert applied.request.denoising_strength is None
    assert applied.request.model == "recorded.safetensors"


def test_image_inspired_setup_copies_only_exact_resources_and_chosen_text():
    checkpoint = GenerationResource(id="checkpoint", role="checkpoint", name="recorded.safetensors",
        hashes={"sha256": "a" * 64}, compatibility=["SDXL"])
    lora = GenerationResource(id="lora", role="lora", name="eyes.safetensors",
        hashes={"sha256": "b" * 64}, weights={"model": .7, "text_encoder": .4})
    unverified = GenerationResource(id="legacy-lora", role="lora", name="unknown.safetensors",
        hashes={}, weights={"model": .5})
    record = GenerationRecord(model="recorded.safetensors", model_hash="a" * 64,
        positive_prompt="entire original prompt", negative_prompt="unwanted",
        steps=28, width=832, height=1216, resources=[checkpoint, lora, unverified],
        loras=[{"name": "legacy-lora", "weight": .5}], raw="PRIVATE_RAW_EVIDENCE_SENTINEL")
    recipe, notes = make_image_inspired_recipe("Selected traits", record,
        selected_text=("blue eyes", "rainy street"), include_model=True, include_sampling=True)
    assert recipe["prompts"]["positive_prompt"] == "blue eyes, rainy street"
    assert recipe["prompts"]["negative_prompt"] == ""
    assert recipe["settings"]["model_hash"] == "a" * 64
    assert recipe["settings"]["steps"] == 28
    assert [item["role"] for item in recipe["resources"]] == ["checkpoint", "lora"]
    assert recipe["resources"][1]["weights"] == {"model": .7, "text_encoder": .4}
    assert "source_binding" not in recipe and "stages" not in recipe
    assert "PRIVATE_RAW_EVIDENCE_SENTINEL" not in str(recipe)
    assert "entire original prompt" not in str(recipe)
    assert any("without an exact" in note for note in notes)
    assert any("LoRA names" in note for note in notes)


def test_image_inspired_setup_keeps_only_chosen_exact_lora_strengths():
    checkpoint = GenerationResource(id="checkpoint", role="checkpoint", name="base.safetensors",
        hashes={"sha256": "a" * 64}, compatibility=["SDXL"])
    eyes = GenerationResource(id="eyes", role="lora", name="eyes.safetensors",
        hashes={"sha256": "b" * 64}, weights={"model": .7, "text_encoder": .4})
    outfit = GenerationResource(id="outfit", role="lora", name="outfit.safetensors",
        hashes={"sha256": "c" * 64}, weights={"model": .6})
    record = GenerationRecord(model="base.safetensors", model_hash="a" * 64,
        resources=[checkpoint, eyes, outfit])
    recipe, _ = make_image_inspired_recipe("Eyes only", record,
        include_model=True, include_sampling=False, selected_lora_indices=(1,))
    assert [item["id"] for item in recipe["resources"]] == ["checkpoint", "eyes"]
    assert recipe["resources"][1]["weights"] == {"model": .7, "text_encoder": .4}
    assert "outfit" not in str(recipe)
    with pytest.raises(ValueError, match="valid individual recorded LoRAs"):
        make_image_inspired_recipe("Wrong type", record, selected_lora_indices=(0,))
    with pytest.raises(ValueError, match="valid individual recorded LoRAs"):
        make_image_inspired_recipe("Wrong index", record, selected_lora_indices=([1],))


def test_image_inspired_lora_strength_override_preserves_other_recorded_evidence(tmp_path):
    checkpoint = GenerationResource(id="checkpoint", role="checkpoint", name="base.safetensors",
        hashes={"sha256": "a" * 64})
    eyes = GenerationResource(id="eyes", role="lora", name="eyes.safetensors",
        hashes={"sha256": "b" * 64}, weights={"model": .123456789, "text_encoder": .4})
    outfit = GenerationResource(id="outfit", role="lora", name="outfit.safetensors",
        hashes={"sha256": "c" * 64}, weights={"model": .6})
    record = GenerationRecord(model="base.safetensors", model_hash="a" * 64,
        resources=[checkpoint, eyes, outfit], raw="SOURCE_EVIDENCE_UNCHANGED")
    original = record.to_dict()
    unchanged, _ = make_image_inspired_recipe("As recorded", record, include_model=True,
        include_sampling=False, selected_lora_indices=(1,))
    assert unchanged["resources"][1]["weights"] == {"model": .123456789, "text_encoder": .4}
    changed, _ = make_image_inspired_recipe("Chosen strength", record, include_model=True,
        include_sampling=False, selected_lora_indices=(1,),
        lora_weight_overrides={1: {"model": .85}})
    assert [row["id"] for row in changed["resources"]] == ["checkpoint", "eyes"]
    assert changed["resources"][1]["weights"] == {"model": .85, "text_encoder": .4}
    assert record.to_dict() == original
    assert "SOURCE_EVIDENCE_UNCHANGED" not in str(changed)
    path = tmp_path / "chosen-strength.json"
    save_recipe(path, changed)
    assert load_recipe(path)["resources"][1]["weights"] == {"model": .85, "text_encoder": .4}


@pytest.mark.parametrize("overrides", [
    {0: {"model": .5}}, {2: {"model": .5}}, {1: {"unknown": .5}},
    {1: {"model": True}}, {1: {"model": "0.5"}},
    {1: {"model": float("nan")}}, {1: {"model": float("inf")}},
    {1: {"model": 11}},
])
def test_image_inspired_lora_strength_override_rejects_unselected_or_invalid(overrides):
    checkpoint = GenerationResource(id="checkpoint", role="checkpoint", name="base.safetensors",
        hashes={"sha256": "a" * 64})
    eyes = GenerationResource(id="eyes", role="lora", name="eyes.safetensors",
        hashes={"sha256": "b" * 64}, weights={"model": .7})
    outfit = GenerationResource(id="outfit", role="lora", name="outfit.safetensors",
        hashes={"sha256": "c" * 64}, weights={"model": .6})
    record = GenerationRecord(model="base.safetensors", model_hash="a" * 64,
        resources=[checkpoint, eyes, outfit])
    with pytest.raises(ValueError, match="strength changes"):
        make_image_inspired_recipe("Invalid override", record, include_model=True,
            include_sampling=False, selected_lora_indices=(1,),
            lora_weight_overrides=overrides)


def test_image_inspired_lora_strength_can_explicitly_correct_invalid_or_missing_value():
    checkpoint = GenerationResource(id="checkpoint", role="checkpoint", name="base.safetensors",
        hashes={"sha256": "a" * 64})
    eyes = GenerationResource(id="eyes", role="lora", name="eyes.safetensors",
        hashes={"sha256": "b" * 64}, weights={"model": "invalid"})
    record = GenerationRecord(model="base.safetensors", model_hash="a" * 64,
        resources=[checkpoint, eyes])
    with pytest.raises(ValueError, match="finite"):
        make_image_inspired_recipe("Needs correction", record, include_model=True,
            include_sampling=False, selected_lora_indices=(1,))
    fixed, _ = make_image_inspired_recipe("Corrected", record, include_model=True,
        include_sampling=False, selected_lora_indices=(1,),
        lora_weight_overrides={1: {"model": .75, "text_encoder": .5}})
    assert fixed["resources"][1]["weights"] == {"model": .75, "text_encoder": .5}
    assert record.resources[1].weights == {"model": "invalid"}


def test_image_inspired_lora_strength_override_requires_exact_selected_resource():
    record = GenerationRecord(model="base.safetensors", model_hash="a" * 64,
        resources=[
            GenerationResource(id="checkpoint", role="checkpoint", name="base.safetensors",
                hashes={"sha256": "a" * 64}),
            GenerationResource(id="inexact", role="lora", name="unknown.safetensors",
                hashes={}, weights={"model": .6}),
        ])
    with pytest.raises(ValueError, match="exact recorded LoRA"):
        make_image_inspired_recipe("Unknown LoRA", record, include_model=True,
            include_sampling=False, selected_lora_indices=(1,),
            lora_weight_overrides={1: {"model": .8}})


def test_image_inspired_structured_parts_keep_authored_lora_strength():
    record = GenerationRecord(model="base.safetensors", model_hash="a" * 64,
        resources=[
            GenerationResource(id="checkpoint", role="checkpoint", name="base.safetensors",
                hashes={"sha256": "a" * 64}),
            GenerationResource(id="eyes", role="lora", name="eyes.safetensors",
                hashes={"sha256": "b" * 64}, weights={"model": .7}),
        ])
    unmodified, _ = make_image_inspired_recipe("Eyes as recorded", record,
        include_model=True, include_sampling=False, selected_lora_indices=(1,))
    assert unmodified["resources"][1]["weights"] == {"model": .7}
    recipe, _ = make_image_inspired_recipe("Eyes and pose", record, include_model=True,
        include_sampling=False, selected_lora_indices=(1,),
        lora_weight_overrides={1: {"text_encoder": .55}},
        selected_parts=({"kind": "pose", "text": "standing"},))
    assert recipe["schema_version"] == 3
    assert recipe["resources"][1]["weights"] == {"model": .7, "text_encoder": .55}


@pytest.fixture
def component_record():
    return GenerationRecord(
        model="recorded.safetensors", model_hash="a" * 64, vae="recorded-vae.safetensors",
        steps=28, raw="SOURCE_EVIDENCE_UNCHANGED",
        resources=[
            GenerationResource(id="sha256:" + "a" * 64, role="checkpoint",
                name="Recorded checkpoint", hashes={"sha256": "a" * 64}),
            GenerationResource(id="sha256:" + "b" * 64, role="lora",
                name="Recorded LoRA", hashes={"sha256": "b" * 64},
                weights={"model": .123456789, "text_encoder": .456789123}),
            GenerationResource(id="sha256:" + "c" * 64, role="vae",
                name="Recorded VAE", hashes={"sha256": "c" * 64}),
        ])


def test_image_component_selection_omits_checkpoint_and_vae_without_clearing_destination(component_record, tmp_path):
    before = component_record.to_dict()
    recipe, _ = make_image_inspired_recipe("Only the LoRA", component_record,
        include_sampling=False, selected_recorded_resource_indices=(1,))
    assert recipe["schema_version"] == 3 and recipe["resource_policy"] == "merge_selected"
    assert recipe["settings"] == {} and recipe["prompt_parts"] == []
    assert [row["role"] for row in recipe["resources"]] == ["lora"]
    assert recipe["resources"][0]["weights"] == {"model": .123456789, "text_encoder": .456789123}
    assert "recorded.safetensors" not in str(recipe) and "recorded-vae.safetensors" not in str(recipe)
    assert "SOURCE_EVIDENCE_UNCHANGED" not in str(recipe)
    assert not {"source_binding", "source_settings", "stages"}.intersection(recipe)
    saved = tmp_path / "lora-only.json"
    save_recipe(saved, recipe)
    current = GenerationPlan.create(None).revise({
        "model": "destination.safetensors", "model_hash": "d" * 64,
        "vae": "destination-vae.safetensors", "positive_prompt": "keep my words",
        "resources": [GenerationResource(id="destination", role="checkpoint",
            name="destination.safetensors", hashes={"sha256": "d" * 64}).to_dict(),
            GenerationResource(id="destination-vae", role="vae", name="destination-vae.safetensors",
                hashes={"sha256": "e" * 64}).to_dict()],
    })
    applied = preview_recipe(load_recipe(saved), current, include_prompts=True)["plan"].request
    assert applied.model == "destination.safetensors" and applied.model_hash == "d" * 64
    assert applied.vae == "destination-vae.safetensors" and applied.positive_prompt == "keep my words"
    assert [row.role for row in applied.resources] == ["checkpoint", "vae", "lora"]
    assert component_record.to_dict() == before


@pytest.mark.parametrize("duplicate", ["id", "sha256"])
def test_apply_holds_a_saved_setup_with_ambiguous_loras(tmp_path, duplicate):
    first = portable_recipe_resource(GenerationResource(id="first-lora",
        role="lora", name="First LoRA", hashes={"sha256": "a" * 64}, weights={"model": .3}))
    second = portable_recipe_resource(GenerationResource(id="second-lora",
        role="lora", name="Second LoRA", hashes={"sha256": "b" * 64}, weights={"model": .7}))
    if duplicate == "id":
        second["id"] = first["id"]
    else:
        second["hashes"] = dict(first["hashes"])
    with pytest.raises(ValueError, match="Choose each LoRA once"):
        make_manual_recipe("New setup", [], resources=(first, second))
    recipe = make_manual_recipe("Older setup", [], resources=(first,))
    recipe["resources"].append(second)
    path = tmp_path / "setup.json"
    save_recipe(path, recipe)
    original = path.read_bytes()
    plan = GenerationPlan.create(None).revise({"positive_prompt": "Keep this draft"})
    digest = plan.digest
    with pytest.raises(ValueError, match="Choose each LoRA once"):
        preview_recipe(load_recipe(path), plan)
    assert path.read_bytes() == original
    assert plan.digest == digest


def test_image_authored_model_and_lora_work_without_recorded_metadata():
    checkpoint = portable_recipe_resource(GenerationResource(id="sha256:" + "d" * 64,
        role="checkpoint", name="Chosen model", hashes={"sha256": "d" * 64}),
        display_label="My chosen model")
    lora = portable_recipe_resource(GenerationResource(id="sha256:" + "e" * 64,
        role="lora", name="Chosen LoRA", hashes={"sha256": "e" * 64},
        weights={"model": .7, "text_encoder": .4}))
    recipe, _ = make_image_inspired_recipe("Authored choices", None,
        include_model=False, include_sampling=False, authored_resources=(checkpoint, lora),
        selected_parts=({"kind": "character", "text": "blue eyes"},))
    assert recipe["schema_version"] == 3 and recipe["resource_policy"] == "merge_selected"
    assert recipe["settings"] == {"model": "", "model_hash": "d" * 64}
    assert recipe["resources"] == [checkpoint, lora]
    applied = preview_recipe(recipe, GenerationPlan.create(None), include_prompts=True)["plan"]
    assert applied.request.positive_prompt == "blue eyes"
    assert applied.request.model == "" and applied.request.model_hash == "d" * 64
    assert applied.request.resources[1].weights == {"model": .7, "text_encoder": .4}
    assert applied.target_context["resource_display_labels"][0]["label"] == "My chosen model"


def test_image_selected_checkpoint_and_vae_supersede_legacy_names_and_hash(component_record):
    component_record.model_hash = "f" * 64  # Explicit exact selection resolves the conflicting legacy field.
    recipe, _ = make_image_inspired_recipe("Exact selections", component_record,
        include_sampling=False, selected_recorded_resource_indices=(0, 2))
    assert recipe["settings"] == {"model": "", "model_hash": "a" * 64, "vae": ""}
    assert [row["role"] for row in recipe["resources"]] == ["checkpoint", "vae"]
    current = GenerationPlan.create(None).revise({"model": "old", "model_hash": "f" * 64,
        "vae": "old-vae", "resources": [GenerationResource(id="old", role="checkpoint",
            name="old", hashes={"sha256": "f" * 64}).to_dict()]})
    applied = preview_recipe(recipe, current)["plan"].request
    assert applied.model == "" and applied.model_hash == "a" * 64 and applied.vae == ""
    assert [row.id for row in applied.resources] == ["sha256:" + "a" * 64, "sha256:" + "c" * 64]


def test_image_authored_checkpoint_replaces_omitted_recorded_checkpoint(component_record):
    authored = portable_recipe_resource(GenerationResource(id="sha256:" + "d" * 64,
        role="checkpoint", name="Chosen model", hashes={"sha256": "d" * 64}))
    recipe, _ = make_image_inspired_recipe("Chosen model and recorded LoRA", component_record,
        include_sampling=True, selected_recorded_resource_indices=(1,), authored_resources=(authored,),
        selected_lora_indices=(1,), lora_weight_overrides={1: {"model": .8}})
    assert recipe["settings"] == {"model": "", "model_hash": "d" * 64, "steps": 28}
    assert recipe["resources"][0]["weights"] == {"model": .8, "text_encoder": .456789123}
    assert component_record.resources[1].weights["model"] == .123456789
    assert "recorded-vae.safetensors" not in str(recipe)


@pytest.mark.parametrize("indices", ["1", [True], [-1], [3], [[1]], [1, 1]])
def test_image_component_selection_rejects_malformed_indices(component_record, indices):
    with pytest.raises(ValueError, match="recorded"):
        make_image_inspired_recipe("Bad selection", component_record,
            selected_recorded_resource_indices=indices)


def test_image_component_selection_rejects_missing_inexact_or_unsupported_records(component_record):
    with pytest.raises(ValueError, match="recorded"):
        make_image_inspired_recipe("Missing", None, include_model=False, include_sampling=False,
            selected_recorded_resource_indices=(0,))
    with pytest.raises(ValueError, match="including recorded"):
        make_image_inspired_recipe("Disabled", component_record, include_model=False,
            selected_recorded_resource_indices=(1,))
    with pytest.raises(ValueError, match="disagree"):
        make_image_inspired_recipe("Conflicting choices", component_record,
            selected_recorded_resource_indices=(1,), selected_lora_indices=())
    component_record.resources[1].hashes = {}
    with pytest.raises(ValueError, match="exact SHA-256"):
        make_image_inspired_recipe("Inexact", component_record, selected_recorded_resource_indices=(1,))
    component_record.resources[1].role = "text_encoder"
    with pytest.raises(ValueError, match="recorded"):
        make_image_inspired_recipe("Unsupported", component_record, selected_recorded_resource_indices=(1,))


@pytest.mark.parametrize("mutation", ["role", "hash", "id_hash", "weights", "weight_type", "weight_range", "path"])
def test_image_authored_components_validate_portable_contract(component_record, mutation):
    row = portable_recipe_resource(component_record.resources[1])
    if mutation == "role": row["role"] = "controlnet"
    elif mutation == "hash": row["hashes"] = {"sha256": "incomplete"}
    elif mutation == "id_hash": row["id"] = "sha256:" + "f" * 64
    elif mutation == "weights": row["weights"] = {"unknown": .5}
    elif mutation == "weight_type": row["weights"] = {"model": True}
    elif mutation == "weight_range": row["weights"] = {"model": 11}
    elif mutation == "path": row["name"] = "D:/private/model.safetensors"
    with pytest.raises(ValueError):
        make_image_inspired_recipe("Invalid authored resource", None,
            include_model=False, include_sampling=False, authored_resources=(row,))


@pytest.mark.parametrize("overlap", ["same_id", "same_hash", "checkpoint", "vae"])
def test_image_component_selection_rejects_ambiguous_recorded_authored_overlap(component_record, overlap):
    index = {"same_id": 1, "same_hash": 1, "checkpoint": 0, "vae": 2}[overlap]
    row = portable_recipe_resource(component_record.resources[index])
    if overlap == "same_hash": row["id"] = "alias-of-same-resource"
    elif overlap in {"checkpoint", "vae"}:
        row["id"] = "sha256:" + "d" * 64
        row["hashes"]["sha256"] = "d" * 64
    with pytest.raises(ValueError, match="only once|only one"):
        make_image_inspired_recipe("Conflicting resources", component_record,
            selected_recorded_resource_indices=(index,), authored_resources=(row,))


def test_image_explicit_empty_component_selection_keeps_only_text_and_legacy_default(component_record):
    legacy, _ = make_image_inspired_recipe("Legacy", component_record)
    assert legacy["schema_version"] == 2
    assert legacy["settings"]["model"] == "recorded.safetensors"
    recipe, _ = make_image_inspired_recipe("Only my text", component_record,
        selected_recorded_resource_indices=(), include_sampling=False, selected_text=("blue eyes",))
    assert recipe["schema_version"] == 3 and recipe["resource_policy"] == "merge_selected"
    assert recipe["settings"] == {} and "resources" not in recipe
    assert recipe["prompt_parts"] == [{"kind": "other", "text": "blue eyes"}]
    with pytest.raises(ValueError, match="Choose prompt text"):
        make_image_inspired_recipe("Nothing chosen", component_record,
            selected_recorded_resource_indices=(), include_sampling=False)


def test_image_authored_resource_mode_keeps_default_recorded_selection(component_record):
    recipe, _ = make_image_inspired_recipe("Keep recorded choices", component_record,
        include_sampling=False, authored_resources=(), selected_lora_indices=(1,))
    assert recipe["schema_version"] == 3 and recipe["resource_policy"] == "merge_selected"
    assert [row["role"] for row in recipe["resources"]] == ["checkpoint", "lora", "vae"]
    assert recipe["resources"][1]["weights"] == {"model": .123456789, "text_encoder": .456789123}
    assert recipe["settings"] == {"model": "", "model_hash": "a" * 64, "vae": ""}


def test_image_inspired_text_only_setup_preserves_new_request_model():
    recipe, notes = make_image_inspired_recipe("Description only", None,
        selected_text=("golden hour",), include_model=False, include_sampling=False)
    assert notes == () and "resources" not in recipe
    current = GenerationPlan.create(None).revise({"model": "chosen.safetensors", "model_hash": "c" * 64})
    applied = preview_recipe(recipe, current, include_prompts=True)["plan"]
    assert applied.request.model == "chosen.safetensors"
    assert applied.request.positive_prompt == "golden hour"
    with pytest.raises(ValueError, match="Choose saved text only"):
        make_image_inspired_recipe("Invalid", None, selected_text=("golden hour",))


def test_image_inspired_edited_parts_use_structured_setup_without_source_authority():
    checkpoint = GenerationResource(id="checkpoint", role="checkpoint", name="base.safetensors",
        hashes={"sha256": "a" * 64}, compatibility=["SDXL"])
    record = GenerationRecord(model="base.safetensors", model_hash="a" * 64,
        positive_prompt="entire original prompt", resources=[checkpoint],
        raw="PRIVATE_RAW_EVIDENCE_SENTINEL")
    recipe, _ = make_image_inspired_recipe("Keep eyes and pose", record,
        selected_text=("blue eyes",), selected_parts=(
            {"kind": "pose", "text": "standing with one hand raised"},),
        include_model=True, include_sampling=False)
    assert recipe["schema_version"] == 3
    assert recipe["prompt_parts"] == [
        {"kind": "other", "text": "blue eyes"},
        {"kind": "pose", "text": "standing with one hand raised"},
    ]
    assert recipe["resource_policy"] == "merge_selected"
    assert [row["role"] for row in recipe["resources"]] == ["checkpoint"]
    assert "PRIVATE_RAW_EVIDENCE_SENTINEL" not in str(recipe)
    assert "entire original prompt" not in str(recipe)
    current = GenerationPlan.create(None)
    applied = preview_recipe(recipe, current, include_prompts=True)["plan"]
    assert applied.request.positive_prompt == "blue eyes, standing with one hand raised"
    assert applied.request.model_hash == "a" * 64
    long_record = GenerationRecord(positive_prompt="x" * 4097)
    with pytest.raises(ValueError, match="Uncheck Recorded positive prompt"):
        make_image_inspired_recipe("Too long", long_record,
            include_recorded_prompt=True, include_model=False,
            include_sampling=False, selected_parts=({"kind": "style", "text": "watercolor"},))


def test_registered_checkpoint_setup_roundtrips_without_executable_name(tmp_path):
    digest = "a" * 64
    resource = GenerationResource(id="sha256:" + digest, role="checkpoint",
        name="Registered checkpoint", hashes={"sha256": digest}, compatibility=["SDXL"])
    label = "My SDXL checkpoint"
    saved = GenerationPlan.create(None).revise({"model": "", "model_hash": digest,
        "resources": [resource.to_dict()], "steps": 35, "positive_prompt": "saved words",
        "target_context": {"resource_display_labels": [{"resource_id": resource.id,
            "role": "checkpoint", "family": "SDXL", "label": label}]}})
    recipe = make_recipe("Registered setup", saved, include_prompts=True)
    assert recipe["settings"]["model"] == ""
    assert recipe["resources"][0]["compatibility"] == ["SDXL"]
    assert recipe["resources"][0]["display_label"] == label
    path = tmp_path / "registered.json"
    save_recipe(path, recipe)
    current = GenerationPlan.create(None).revise({"model": "old-executable.safetensors",
        "model_hash": "b" * 64, "steps": 20, "seed": 17, "positive_prompt": "current words"})
    before = current.to_dict()
    preview = preview_recipe(load_recipe(path), current)
    applied = preview["plan"]
    assert applied.request.model == ""
    assert applied.request.model_hash == digest
    assert applied.request.resources[0].compatibility == ["SDXL"]
    assert applied.target_context["resource_display_labels"][0]["label"] == label
    assert "display_label" not in applied.request.resources[0].to_dict()
    assert applied.request.steps == 35
    assert applied.request.seed == 17
    assert applied.request.positive_prompt == "current words"
    assert current.to_dict() == before
    assert preview_recipe(recipe, current, include_prompts=True)["plan"].request.positive_prompt == "saved words"


def test_hash_only_recipe_requires_exact_registered_checkpoint():
    digest = "a" * 64
    resource = GenerationResource(id="sha256:" + digest, role="checkpoint",
        name="Registered checkpoint", hashes={"sha256": digest}, compatibility=["SDXL"])
    plan = GenerationPlan.create(None).revise({"model": "", "model_hash": digest,
        "resources": [resource.to_dict()]})
    recipe = make_recipe("Exact checkpoint", plan)
    recipe["resources"] = []
    with pytest.raises(ValueError, match="exact registered checkpoint"):
        preview_recipe(recipe, GenerationPlan.create(None))
    recipe = make_recipe("Exact checkpoint", plan)
    recipe["resources"][0]["hashes"]["sha256"] = "b" * 64
    with pytest.raises(ValueError, match="hashes differ"):
        preview_recipe(recipe, GenerationPlan.create(None))
    recipe = make_recipe("Exact checkpoint", plan)
    del recipe["settings"]["model"]
    with pytest.raises(ValueError, match="model name or an explicit registered checkpoint"):
        preview_recipe(recipe, GenerationPlan.create(None))
    recipe = make_recipe("Exact checkpoint", plan)
    recipe["resources"][0]["display_label"] = "D:/private/model.safetensors"
    with pytest.raises(ValueError, match="display label"):
        preview_recipe(recipe, GenerationPlan.create(None))
    recipe = make_recipe("Exact checkpoint", plan)
    recipe["resources"][0]["compatibility"] = ["Wan2.2/I2V"]
    assert preview_recipe(recipe, GenerationPlan.create(None))["plan"].request.resources[0].compatibility == ["Wan2.2/I2V"]


def test_output_goal_preset_roundtrip_is_advisory_and_legacy_remains_readable(tmp_path):
    plan = GenerationPlan.create(None, intent="new").revise({"width": 512, "height": 512,
        "target_context": {"output_goal": {"schema_id": "collectigen.output-goal.v1", "final_width": 2048,
            "final_height": 2048, "detail_preference": "faithful", "preset": "lower_memory",
            "recommendation": {"can_execute": True}}}})
    recipe = make_recipe("Smaller base", plan)
    save_recipe(tmp_path / "output.json", recipe)
    loaded = load_recipe(tmp_path / "output.json")
    applied = preview_recipe(loaded, GenerationPlan.create(None, intent="new"))["plan"]
    assert applied.target_context["output_goal"]["preset"] == "lower_memory"
    assert "recommendation" not in applied.target_context["output_goal"]
    del loaded["finishing"]["output_goal"]["preset"]
    assert preview_recipe(loaded, plan)["plan"].target_context["output_goal"]["final_width"] == 2048
    loaded["finishing"]["output_goal"]["preset"] = []
    with pytest.raises(ValueError, match="preset"):
        preview_recipe(loaded, plan)


def test_recipe_same_exact_source_can_apply_saved_stage_without_changing_identity():
    saved = image_plan("a", prompt="saved", steps=35, model="saved.safetensors")
    current = image_plan("a", prompt="current", steps=20, model="current.safetensors")
    result = preview_recipe(make_recipe("Same source", saved), current)
    assert result["plan"].request.stages[0].inputs == current.request.stages[0].inputs
    assert result["plan"].request.denoising_strength == saved.request.denoising_strength
    assert result["plan"].source_identity == current.source_identity
    assert result["plan"].safety_policy == current.safety_policy


def test_recipe_file_contains_only_allowlisted_setup_and_no_source_knowledge(tmp_path):
    from core.annotation import GenerationRecord
    raw = "SOURCE_RAW_PRIVATE_SENTINEL"
    source = GenerationRecord(raw={"private": raw}, positive_prompt="SOURCE_PROMPT_PRIVATE_SENTINEL")
    plan = GenerationPlan.create(source, source_identity={"collection": [{"image_sha256": "a" * 64,
        "private_path": "D:/private/source.png"}]}).revise({
        "model": "safe.safetensors", "model_hash": "c" * 64,
        "positive_prompt": "CURRENT_PROMPT_PRIVATE_SENTINEL", "steps": 23,
        "stages": [GenerationStage(inputs=[GenerationInput(kind="mask", reference="MASK_PAYLOAD_PRIVATE_SENTINEL")]).to_dict()],
        "target_context": {"output_goal": {"schema_id": "collectigen.output-goal.v1",
            "final_width": 512, "final_height": 512, "detail_preference": "faithful",
            "private_path": "D:/private/finish.png"}, "machine_path": "D:/private/model.safetensors"}})
    recipe = make_recipe("Minimal", plan)
    path = tmp_path / "minimal.json"
    save_recipe(path, recipe)
    raw_recipe = path.read_text(encoding="utf-8")
    for secret in (raw, "SOURCE_PROMPT_PRIVATE_SENTINEL", "CURRENT_PROMPT_PRIVATE_SENTINEL",
                   "MASK_PAYLOAD_PRIVATE_SENTINEL", "D:/private/"):
        assert secret not in raw_recipe
    assert recipe["source_binding"] == ["a" * 64]
    assert recipe["finishing"]["output_goal"]["final_width"] == 512
    assert "prompts" not in recipe
    explicit = make_recipe("Prompts", plan, include_prompts=True)
    assert explicit["prompts"]["positive_prompt"] == "CURRENT_PROMPT_PRIVATE_SENTINEL"


def test_recipe_stage_settings_and_seed_sync_on_matching_source():
    saved = image_plan("a", prompt="saved", steps=35, model="saved.safetensors")
    current = image_plan("a", prompt="current", steps=20, model="current.safetensors").revise({"seed": 17})
    stage = current.request.stages[0].to_dict(); stage["steps"] = 20; stage["seeds"] = [17]
    current = current.revise({"stages": [stage]})
    candidate = preview_recipe(make_recipe("Same source", saved), current)["plan"]
    assert candidate.request.steps == 35
    assert candidate.request.stages[0].steps == 35
    assert candidate.request.stages[0].seeds == [17]
    assert candidate.request.stages[0].inputs == current.request.stages[0].inputs


def test_source_bound_recipe_on_new_goal_keeps_current_inputs_and_reports_limit():
    saved = image_plan("a", prompt="saved", steps=35, model="saved.safetensors")
    current = GenerationPlan.create(None).revise({"steps": 20})
    result = preview_recipe(make_recipe("Source-bound", saved), current)
    assert result["plan"].request.steps == 35
    assert result["plan"].request.stages == []
    assert any("another source" in note for note in result["notes"])


def test_recipe_preserves_exact_text_encoder_slot_without_private_provenance():
    from core.annotation import GenerationResource
    plan = GenerationPlan.create(None).revise({"resources": [GenerationResource(
        id="encoder-1", role="text_encoder", name="encoder.safetensors",
        hashes={"sha256": "f" * 64}, provenance={"swarm_parameter": "t5xxlmodel",
        "private_path": "D:/private/encoder.safetensors"}).to_dict()]})
    recipe = make_recipe("Encoder", plan)
    assert recipe["resources"][0]["provenance"] == {"swarm_parameter": "t5xxlmodel"}
    assert "D:/private" not in str(recipe)
    applied = preview_recipe(recipe, GenerationPlan.create(None))["plan"]
    assert applied.request.resources[0].provenance == {"swarm_parameter": "t5xxlmodel"}


def test_recipe_preview_discloses_retained_regions_and_changed_canvas():
    spec = empty_region_spec(512, 512)
    spec["regions"] = [dict(x=.1, y=.1, width=.4, height=.4,
                            strength=.8, prompt="private regional text")]
    current = GenerationPlan.create(None).revise({"width": 512, "height": 512,
        "positive_prompt": "current global", "target_context": {"regional_prompt": spec}})
    saved = GenerationPlan.create(None).revise({"width": 768, "height": 768,
        "positive_prompt": "recipe global"})
    result = preview_recipe(make_recipe("Changed canvas", saved, include_prompts=True),
                            current, include_prompts=True)
    assert result["plan"].target_context["regional_prompt"] == spec
    assert (result["plan"].request.width, result["plan"].request.height) == (768, 768)
    assert any(row["setting"] == "Regional prompts" and "old" not in row["after"]
               and "768 × 768" in row["after"] for row in result["changes"])
    assert any("use the rectangles" in note and "remove all regions" in note
               for note in result["notes"])
    assert "private regional text" not in str(result["changes"] + result["notes"])
    assert current.target_context["regional_prompt"] == spec


def test_recipe_prompt_opt_in_names_retained_regional_text_without_changing_it():
    spec = empty_region_spec(512, 512)
    spec["regions"] = [dict(x=.1, y=.1, width=.4, height=.4,
                            strength=.8, prompt="left scene")]
    current = GenerationPlan.create(None).revise({"width": 512, "height": 512,
        "positive_prompt": "first global", "target_context": {"regional_prompt": spec}})
    saved = GenerationPlan.create(None).revise({"width": 512, "height": 512,
        "positive_prompt": "second global"})
    result = preview_recipe(make_recipe("New words", saved, include_prompts=True),
                            current, include_prompts=True)
    assert result["plan"].target_context["regional_prompt"] == spec
    assert any("global prompt changes" in note.lower() and "regional text" in note
               for note in result["notes"])
