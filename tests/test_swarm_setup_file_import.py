"""Synthetic selected-file tests; never read a SwarmUI installation/account."""
from __future__ import annotations

import hashlib
from copy import deepcopy
import json
import os

import pytest

from core.annotation import GenerationResource
from core.generation_recipes import make_manual_recipe, portable_recipe_resource
from core import swarm_setup_file_import as importer


def test_qualified_text_export_round_trip_and_opt_in_prompts(tmp_path):
    recipe = make_manual_recipe("Reusable portrait", [{"kind": "character", "text": "silver hair"},
        {"kind": "style", "text": "soft light"}], negative_prompt="",
        settings={"steps": 24, "cfg_scale": 7.5, "width": 1024, "height": 768,
                  "sampler": "euler", "scheduler": "normal"})
    without = importer.translate_text_setup_to_swarm(recipe)
    assert "prompt" not in without[recipe["name"]]["param_map"]
    exported = importer.translate_text_setup_to_swarm(recipe, include_prompts=True)
    path = tmp_path / "qualified-preset.json"
    path.write_text(json.dumps(exported), encoding="utf-8")
    row = importer.read_swarm_setup_file(path).presets[0]
    assert row.positive_prompt == "silver hair, soft light"
    assert row.negative_prompt == ""
    assert row.settings == recipe["settings"]
    assert not row.held_fields


@pytest.mark.parametrize("title", ["Draft v1.2", "A & B", "A//B", "A/ B", "A\\B",
                                    "A/CON", "Lpt9", "A\u200bB"])
def test_export_refuses_titles_rewritten_by_swarm(title):
    recipe = make_manual_recipe(title, [], settings={"steps": 24})
    with pytest.raises(ValueError, match="SwarmUI would change this setup title"):
        importer.translate_text_setup_to_swarm(recipe)


def test_export_preserves_swarm_title_groups_and_unicode():
    title = "Portraits/Café"
    recipe = make_manual_recipe(title, [], settings={"steps": 24})
    assert importer.translate_text_setup_to_swarm(recipe)[title]["title"] == title


@pytest.mark.parametrize("settings", ({"steps": True}, {"cfg_scale": 7.123},
    {"width": 1024}, {"width": 1025, "height": 768}, {"steps": 151}))
def test_export_rejects_settings_that_do_not_round_trip(settings):
    recipe = make_manual_recipe("Test", [{"kind": "other", "text": "soft light"}], settings=settings)
    with pytest.raises(ValueError):
        importer.translate_text_setup_to_swarm(recipe, include_prompts=True)


def test_export_blocks_model_choices_and_dynamic_prompt_instead_of_losing_them():
    recipe = make_manual_recipe("Text only", [{"kind": "other", "text": "soft light"}])
    with pytest.raises(ValueError, match="no qualified"):
        importer.translate_text_setup_to_swarm(recipe)
    recipe["settings"]["vae"] = ""
    with pytest.raises(ValueError, match="model components"):
        importer.translate_text_setup_to_swarm(recipe, include_prompts=True)
    recipe["settings"] = {}
    recipe["prompt_parts"][0]["text"] = "{value}, soft light"
    with pytest.raises(ValueError, match="prompt syntax"):
        importer.translate_text_setup_to_swarm(recipe, include_prompts=True)


@pytest.mark.parametrize("positive_prompt", ["", "   "])
def test_export_rejects_blank_legacy_positive_prompt_when_shared(positive_prompt):
    recipe = {
        "schema_version": 2,
        "name": "Legacy",
        "settings": {"steps": 24},
        "prompts": {"positive_prompt": positive_prompt, "negative_prompt": ""},
    }
    with pytest.raises(ValueError, match="Export it as CollectiGen JSON"):
        importer.translate_text_setup_to_swarm(recipe, include_prompts=True)
    exported = importer.translate_text_setup_to_swarm(recipe)
    assert exported["Legacy"]["param_map"] == {"steps": "24"}


def test_export_preserves_explicit_negative_clear_with_absent_positive():
    recipe = make_manual_recipe("Clear negative", [], negative_prompt="")
    exported = importer.translate_text_setup_to_swarm(recipe, include_prompts=True)
    assert exported["Clear negative"]["param_map"] == {"negativeprompt": ""}


def test_export_preserves_unicode_and_absent_negative_and_refuses_long_positive(tmp_path):
    recipe = make_manual_recipe("肖像", [{"kind": "other", "text": "銀色の髪"}])
    translated = importer.translate_text_setup_to_swarm(recipe, include_prompts=True)
    assert "negativeprompt" not in translated["肖像"]["param_map"]
    path = tmp_path / "unicode.json"
    path.write_text(json.dumps(translated, ensure_ascii=False), encoding="utf-8")
    assert importer.read_swarm_setup_file(path).presets[0].positive_prompt == "銀色の髪"
    recipe["prompt_parts"] = [{"kind": "other", "text": "x" * 4096}, {"kind": "other", "text": "light"}]
    with pytest.raises(ValueError, match="prompt syntax"):
        importer.translate_text_setup_to_swarm(recipe, include_prompts=True)


@pytest.mark.parametrize("extra, expected", [
    ({}, (("style/b", "0.4", "0.4", True), ("style/a", "-0.2", "-0.2", True))),
    ({"loratencweights": "0, 0.7"}, (("style/b", "0.4", "0", False),
                                      ("style/a", "-0.2", "0.7", False))),
    ({"loraweights": "0.4"}, None),
    ({"loraweights": "0.4,NaN"}, None),
    ({"loraweights": "0.4,11"}, None),
    ({"loraweights": "0.4001, -0.2"}, None),
    ({"loraweights": "0.4000, -0.2"}, (("style/b", "0.4000", "0.4000", True),
                                       ("style/a", "-0.2", "-0.2", True))),
    ({"loratencweights": "0,"}, None),
    ({"loras": "style/b,STYLE/B"}, None),
    ({"loras": "style/b\n|||\nstyle/a"}, None),
    ({"lorasectionconfinement": "0,1"}, None),
])
def test_read_only_lora_stack_preview_preserves_order_and_refuses_ambiguous_lists(tmp_path, extra, expected):
    path = _export(tmp_path, {"loras": "style/b, style/a", "loraweights": "0.4, -0.2", **extra})
    review = importer.read_swarm_setup_file(path)
    if expected is None:
        with pytest.raises(ValueError):
            importer.inspect_swarm_setup_lora_stack(review.presets[0])
    else:
        assert importer.inspect_swarm_setup_lora_stack(review.presets[0]) == expected
    assert importer.inspect_swarm_setup_resource_references(review, "Example") == ()
    evidence = importer.selected_swarm_setup_evidence(review, "Example")
    assert evidence["selected_row"]["param_map"]["loras"] == review.presets[0].source_row["param_map"]["loras"]
    assert "resolved_resources" not in evidence


def test_ordered_lora_matches_bind_exact_weights_to_saved_setup_and_draft(tmp_path):
    from core.generation_planning import GenerationPlan
    from core.generation_recipes import load_recipe, preview_recipe
    from core.generation_saved_work import read_recipe_import_evidence, save_named_recipe

    path = _export(tmp_path, {"loras": "style/b, style/a", "loraweights": "0.4,-0.2",
                              "loratencweights": "0,0.7"})
    review = importer.read_swarm_setup_file(path)
    matches, rows = [], []
    for source, digest, model, encoder in (("style/b", "b" * 64, .4, 0), ("style/a", "a" * 64, -.2, .7)):
        exact = GenerationResource(id="sha256:" + digest, role="lora", name="Similar style",
                                   hashes={"sha256": digest}, weights={"model": model, "text_encoder": encoder})
        rows.append(portable_recipe_resource(exact))
        matches.append({"name": source, "resource_id": exact.id, "sha256": digest})
    evidence = importer.selected_swarm_setup_evidence(review, "Example", resolved_loras=matches)
    recipe = make_manual_recipe("Matched styles", [], resources=rows)
    saved = save_named_recipe(tmp_path, recipe, operation_id="a" * 32, import_evidence=evidence)
    assert read_recipe_import_evidence(tmp_path, saved)["import"] == evidence
    draft = preview_recipe(load_recipe(saved), GenerationPlan.create(None))["plan"]
    assert [(row.id, row.weights) for row in draft.request.resources] == [
        (row["id"], row["weights"]) for row in rows]
    with pytest.raises(ValueError, match="source order"):
        importer.validate_swarm_setup_evidence(evidence, recipe={**recipe, "resources": rows[::-1]})
    changed = [{**rows[0], "weights": {"model": .5, "text_encoder": 0}}, rows[1]]
    with pytest.raises(ValueError, match="strength differs"):
        importer.validate_swarm_setup_evidence(evidence, recipe={**recipe, "resources": changed})
    with pytest.raises(ValueError, match="Match every LoRA"):
        importer.selected_swarm_setup_evidence(review, "Example", resolved_loras=matches[:1])
    with pytest.raises(ValueError, match="distinct exact"):
        importer.selected_swarm_setup_evidence(review, "Example", resolved_loras=[
            matches[0], {**matches[0], "name": "style/a"}])
    precise = importer.read_swarm_setup_file(_export(
        tmp_path, {"loras": "style/b, style/a", "loraweights": "0.4001,-0.2"}))
    with pytest.raises(ValueError, match="three decimal places"):
        importer.selected_swarm_setup_evidence(precise, "Example", resolved_loras=matches)


def test_source_model_choices_need_explicit_exact_resource_and_match_saved_setup(tmp_path):
    review = importer.read_swarm_setup_file(_export(tmp_path, {
        "prompt": "silver hair", "model": "same-name.safetensors", "vae": "matching.vae",
        "loras": "style-a, style-b", "loraweights": "0.4,0.8",
    }))
    references = importer.inspect_swarm_setup_resource_references(review, "Example")
    assert references == (
        {"field": "model", "source_value": "same-name.safetensors", "role": "checkpoint"},
        {"field": "vae", "source_value": "matching.vae", "role": "vae"},
    )
    exact = GenerationResource(id="sha256:" + "a" * 64, role="checkpoint",
        name="Registered", hashes={"sha256": "a" * 64}, compatibility=["SDXL"])
    row = portable_recipe_resource(exact, display_label="My exact checkpoint")
    recipe = make_manual_recipe("Example", [{"kind": "other", "text": "silver hair"}],
                                resources=[row], settings={"model": "", "model_hash": "a" * 64})
    choice = {"field": "model", "source_value": "same-name.safetensors",
              "role": "checkpoint", "resource_id": exact.id, "sha256": "a" * 64}
    evidence = importer.selected_swarm_setup_evidence(
        review, "Example", resolved_resources=[choice])
    assert importer.validate_swarm_setup_evidence(evidence, recipe=recipe) == evidence
    assert any(item["field"] == "loras" for item in evidence["held_fields"])
    wrong = deepcopy(evidence)
    wrong["resolved_resources"][0]["source_value"] = "other-name"
    with pytest.raises(ValueError, match="source reference"):
        importer.validate_swarm_setup_evidence(wrong, recipe=recipe)
    wrong = deepcopy(evidence)
    wrong["resolved_resources"][0]["resource_id"] = "sha256:" + "b" * 64
    with pytest.raises(ValueError, match="saved setup"):
        importer.validate_swarm_setup_evidence(wrong, recipe=recipe)
    with pytest.raises(ValueError, match="saved setup"):
        importer.validate_swarm_setup_evidence(evidence, recipe=make_manual_recipe(
            "Example", [{"kind": "other", "text": "silver hair"}]))


def test_composed_source_model_conflict_needs_named_contributor_and_exact_setup_row(tmp_path):
    path = tmp_path / "presets.json"
    path.write_text(json.dumps({
        "Character": {"title": "Character", "param_map": {
            "prompt": "silver hair", "model": "character-model.safetensors",
            "vae": "shared-vae.safetensors"}},
        "Style": {"title": "Style", "param_map": {
            "prompt": "cinematic", "model": "style-model.safetensors",
            "vae": "shared-vae.safetensors", "loras": "style-a, style-b"}},
    }), encoding="utf-8")
    review = importer.read_swarm_setup_file(path)
    keys = ("Character", "Style")
    references = importer.inspect_swarm_setup_composition_resources(review, keys)
    assert [(row["preset_key"], row["field"], row["source_value"]) for row in references] == [
        ("Character", "model", "character-model.safetensors"),
        ("Character", "vae", "shared-vae.safetensors"),
        ("Style", "model", "style-model.safetensors"),
        ("Style", "vae", "shared-vae.safetensors"),
    ]
    exact = GenerationResource(id="sha256:" + "a" * 64, role="checkpoint",
        name="Exact", hashes={"sha256": "a" * 64}, compatibility=["SDXL"])
    recipe = make_manual_recipe("Character + Style", [{"kind": "other", "text": "silver hair, cinematic"}],
        resources=[portable_recipe_resource(exact, display_label="Exact")],
        settings={"model": "", "model_hash": "a" * 64})
    choice = {"preset_key": "Style", "field": "model", "source_value": "style-model.safetensors",
              "role": "checkpoint", "resource_id": exact.id, "sha256": "a" * 64}
    evidence = importer.composed_swarm_setup_evidence(review, keys, {},
                                                      resolved_resources=[choice])
    assert importer.validate_swarm_setup_evidence(evidence, recipe=recipe) == evidence
    assert any(row["field"] == "loras" for row in evidence["held_fields"])
    old_evidence = importer.composed_swarm_setup_evidence(review, keys, {})
    assert importer.validate_swarm_setup_evidence(old_evidence, recipe=recipe) == old_evidence
    changed = deepcopy(evidence)
    changed["resolved_resources"][0]["preset_key"] = "Character"
    with pytest.raises(ValueError, match="source reference"):
        importer.validate_swarm_setup_evidence(changed, recipe=recipe)
    with pytest.raises(ValueError, match="saved setup"):
        importer.validate_swarm_setup_evidence(evidence, recipe=make_manual_recipe(
            "No model", [{"kind": "other", "text": "silver hair"}]))


def _export(tmp_path, params=None, **row_fields):
    row = {"title": "Example", "param_map": params or {}}
    row.update(row_fields)
    path = tmp_path / "presets.json"
    path.write_text(json.dumps({"Example": row}), encoding="utf-8")
    return path


def _preset(tmp_path, params=None, **row_fields):
    return importer.read_swarm_setup_file(_export(tmp_path, params, **row_fields)).presets[0]


def test_literal_proposal_maps_canonical_settings_without_writing(tmp_path):
    path = _export(tmp_path, {
        "prompt": "blue eyes, café street", "negativeprompt": "blur",
        "steps": "30", "cfgscale": "7.5", "width": "1024", "height": "768",
        "sampler": "euler", "scheduler": "normal",
    }, description="A synthetic example", author="Test", is_starred=False)
    before = path.read_bytes()
    review = importer.read_swarm_setup_file(path)
    preset = importer.select_swarm_setup_preset(review, "Example")
    assert preset.settings == {"steps": 30, "cfg_scale": 7.5, "width": 1024,
                               "height": 768, "sampler": "euler", "scheduler": "normal"}
    assert type(preset.settings["steps"]) is int
    assert type(preset.settings["cfg_scale"]) is float
    assert preset.prompt_state == preset.negative_prompt_state == "literal"
    assert not preset.held_fields
    recipe = make_manual_recipe(preset.title, [{"kind": "other", "text": preset.positive_prompt}],
                                negative_prompt=preset.negative_prompt, settings=preset.settings)
    assert recipe["settings"] == preset.settings
    assert review.source_sha256 == hashlib.sha256(before).hexdigest()
    importer.recheck_swarm_setup_file(review)
    assert path.read_bytes() == before
    with pytest.raises(ValueError, match="exact file review"):
        importer.select_swarm_setup_preset(review, "example")


@pytest.mark.parametrize("params,value,state", [({}, None, "absent"),
    ({"negativeprompt": ""}, "", "literal"), ({"negativeprompt": "blur"}, "blur", "literal")])
def test_missing_and_explicit_empty_negative_are_distinct(tmp_path, params, value, state):
    preset = _preset(tmp_path, params)
    assert preset.negative_prompt == value
    assert preset.negative_prompt_state == state


@pytest.mark.parametrize("prompt", ["", " \t\n"])
def test_blank_positive_does_not_create_empty_literal_setup(tmp_path, prompt):
    preset = _preset(tmp_path, {"prompt": prompt})
    assert preset.prompt_state == "held" and preset.positive_prompt is None
    assert preset.negative_prompt is None and preset.settings == {}
    with pytest.raises(ValueError, match="Choose prompt text"):
        make_manual_recipe(preset.title, [], negative_prompt=preset.negative_prompt,
                           settings=preset.settings)
    preset = _preset(tmp_path, {"prompt": prompt, "steps": "30"})
    assert preset.settings == {"steps": 30} and preset.positive_prompt is None


@pytest.mark.parametrize("prompt", ["{value}, portrait", "<lora:example:1>",
    "(portrait:1.2)", "__wildcard__", "portrait BREAK street", "portrait AND street"])
def test_dynamic_or_weighted_syntax_is_held_on_both_sides(tmp_path, prompt):
    preset = _preset(tmp_path, {"prompt": prompt, "negativeprompt": prompt})
    assert preset.prompt_state == preset.negative_prompt_state == "held"
    assert preset.positive_prompt is preset.negative_prompt is None
    assert {item.field: item.value for item in preset.held_fields} == {
        "prompt": prompt, "negativeprompt": prompt}


def test_resource_seed_unknown_and_artwork_are_inert_evidence(tmp_path, monkeypatch):
    artwork = tmp_path / "must-not-read.png"
    artwork.write_bytes(b"not-an-image")
    path = _export(tmp_path, {"model": "example.safetensors", "vae": "vae.safetensors",
        "loras": "example", "seed": "123", "controlnetimage": str(artwork)},
        preview_image=str(artwork), future_metadata={"url": "https://invalid.example/artwork"})
    real_open = importer.os.open
    opened = []

    def selected_file_only(candidate, flags, *args, **kwargs):
        assert candidate == path
        opened.append(candidate)
        return real_open(candidate, flags, *args, **kwargs)

    monkeypatch.setattr(importer.os, "open", selected_file_only)
    preset = importer.read_swarm_setup_file(path).presets[0]
    held = {item.field: item for item in preset.held_fields}
    assert set(held) == {"model", "vae", "loras", "seed", "controlnetimage",
                         "preview_image", "source.future_metadata"}
    assert held["preview_image"].value == ""
    assert held["seed"].value == "123" and preset.settings == {}
    assert opened == [path]


@pytest.mark.parametrize("params", [{"width": "1024"}, {"height": "768"},
    {"width": "1024", "height": "777"}, {"width": "777", "height": "768"}])
def test_size_never_imports_half_a_pair(tmp_path, params):
    preset = _preset(tmp_path, params)
    assert not preset.settings
    assert {item.field for item in preset.held_fields} == set(params)


@pytest.mark.parametrize("key,value", [("steps", "0"), ("steps", "151"), ("steps", "1.0"),
    ("cfgscale", "50.1"), ("cfgscale", "7.123"), ("cfgscale", "NaN"),
    ("cfgscale", "1e1"), ("cfgscale", "-1"),
    ("width", "63"), ("height", "2112"), ("sampler", "<dynamic>"), ("scheduler", " ")])
def test_unqualified_setting_values_are_held(tmp_path, key, value):
    preset = _preset(tmp_path, {key: value})
    assert preset.settings == {}
    assert [(item.field, item.value) for item in preset.held_fields] == [(key, value)]


def test_supported_numeric_boundaries(tmp_path):
    preset = _preset(tmp_path, {"steps": "150", "cfgscale": "50", "width": "64", "height": "2048"})
    assert preset.settings == {"steps": 150, "cfg_scale": 50.0, "width": 64, "height": 2048}
    assert _preset(tmp_path, {"steps": "1", "cfgscale": "0"}).settings == {"steps": 1, "cfg_scale": 0.0}
    assert _preset(tmp_path, {"cfgscale": "7.12000"}).settings == {"cfg_scale": 7.12}


@pytest.mark.parametrize("raw", [
    '{"X":{"title":"X","param_map":{}},"X":{"title":"X","param_map":{}}}',
    '{"X":{"title":"X","title":"X","param_map":{}}}',
    '{"X":{"title":"X","param_map":{"prompt":"a","prompt":"b"}}}',
])
def test_duplicate_keys_are_rejected_at_every_level(tmp_path, raw):
    path = tmp_path / "duplicate.json"
    path.write_text(raw, encoding="utf-8")
    with pytest.raises(ValueError, match="duplicate keys"):
        importer.read_swarm_setup_file(path)


@pytest.mark.parametrize("payload", [[], {}, {"X": {"title": "Y", "param_map": {}}},
    {"X": {"title": "X", "param_map": {"steps": 30}}},
    {"X": {"title": "X", "param_map": {}, "is_starred": 1}},
    {"X": {"title": "X", "param_map": {}, "author": []}},
    {"X": {"title": "X", "param_map": {}, "preview_image": {}}},
    {"X": {"title": "X", "param_map": {"prompt": "\ud800"}}},
    {"X": {"title": "X", "param_map": {"prompt": "a" * 16385}}},
    {"X": {"title": "X", "param_map": {str(i): "" for i in range(129)}}},
    {str(i): {"title": str(i), "param_map": {}} for i in range(257)},
    {"X": {"title": "X", "param_map": {}, "nested": [[[[[[[[[0]]]]]]]]]}},
])
def test_unqualified_shapes_and_bounds_are_rejected(tmp_path, payload):
    path = tmp_path / "invalid.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    with pytest.raises(ValueError):
        importer.read_swarm_setup_file(path)


@pytest.mark.parametrize("raw", [b"\xff", b"{bad", b'{"X":NaN}', b'{"X":1e999}'])
def test_invalid_utf8_json_and_nonfinite_values_are_rejected(tmp_path, raw):
    path = tmp_path / "invalid.json"
    path.write_bytes(raw)
    with pytest.raises(ValueError):
        importer.read_swarm_setup_file(path)


def test_oversized_json_integer_explains_how_to_recover(tmp_path):
    import sys

    path = tmp_path / "invalid.json"
    raw = b'{"X":{"title":"X","param_map":{},"metadata":' + b"9" * 4301 + b"}}"
    path.write_bytes(raw)
    previous_limit = sys.get_int_max_str_digits()
    try:
        sys.set_int_max_str_digits(4300)
        with pytest.raises(ValueError, match="Correct it in SwarmUI and export the preset again"):
            importer.read_swarm_setup_file(path)
    finally:
        sys.set_int_max_str_digits(previous_limit)
    assert path.read_bytes() == raw


def test_file_byte_limit_is_checked_before_open(tmp_path, monkeypatch):
    path = tmp_path / "oversized.json"
    path.write_bytes(b" " * (importer.MAX_FILE_BYTES + 1))
    monkeypatch.setattr(importer.os, "open", lambda *args, **kwargs: pytest.fail("opened oversized file"))
    with pytest.raises(ValueError, match="1 MiB"):
        importer.read_swarm_setup_file(path)


def test_prompt_part_limit_is_held_without_truncation(tmp_path):
    preset = _preset(tmp_path, {"prompt": "a" * 4097, "negativeprompt": "b" * 16384})
    assert preset.positive_prompt is None and preset.prompt_state == "held"
    assert preset.held_fields[0].value == "a" * 4097
    assert preset.negative_prompt == "b" * 16384


def test_utf8_bom_and_multiple_exact_choices(tmp_path):
    path = _export(tmp_path, {"prompt": "portrait"})
    payload = json.loads(path.read_text(encoding="utf-8"))
    payload["Other"] = {"title": "Other", "param_map": {"steps": "20"}}
    path.write_text(json.dumps(payload), encoding="utf-8-sig")
    review = importer.read_swarm_setup_file(path)
    assert tuple(item.key for item in review.presets) == ("Example", "Other")
    assert importer.select_swarm_setup_preset(review, "Other").settings == {"steps": 20}


def test_exact_hash_recheck_detects_same_size_restored_timestamp_change(tmp_path):
    path = _export(tmp_path, {"prompt": "portrait"})
    review = importer.read_swarm_setup_file(path)
    state = path.stat()
    path.write_bytes(path.read_bytes().replace(b"portrait", b"landform"))
    os.utime(path, ns=(state.st_atime_ns, state.st_mtime_ns))
    with pytest.raises(ValueError, match="changed after review"):
        importer.recheck_swarm_setup_file(review)


def test_replaced_or_missing_source_fails_recheck(tmp_path):
    path = _export(tmp_path, {"prompt": "portrait"})
    review = importer.read_swarm_setup_file(path)
    replacement = tmp_path / "replacement.json"
    replacement.write_bytes(path.read_bytes())
    replacement.replace(path)
    with pytest.raises(ValueError, match="changed after review"):
        importer.recheck_swarm_setup_file(review)
    path.unlink()
    with pytest.raises(OSError):
        importer.recheck_swarm_setup_file(review)


def test_selected_alternate_stream_is_refused_before_path_access(tmp_path, monkeypatch):
    def unexpected_access(_path):
        pytest.fail("The alternate stream reached the filesystem path check.")

    monkeypatch.setattr(importer, "_assert_unredirected", unexpected_access)
    with pytest.raises(ValueError, match="regular SwarmUI JSON export"):
        importer.read_swarm_setup_file(tmp_path / "preset.json:other.json")


def test_cancellation_before_read_and_during_read_closes_handle(tmp_path, monkeypatch):
    path = _export(tmp_path, {"prompt": "portrait"})
    real_open, real_close = importer.os.open, importer.os.close
    opened, closed = [], []

    def track_open(*args, **kwargs):
        descriptor = real_open(*args, **kwargs)
        opened.append(descriptor)
        return descriptor

    def track_close(descriptor):
        closed.append(descriptor)
        return real_close(descriptor)

    monkeypatch.setattr(importer.os, "open", track_open)
    monkeypatch.setattr(importer.os, "close", track_close)
    with pytest.raises(InterruptedError):
        importer.read_swarm_setup_file(path, should_cancel=lambda: True)
    assert opened == []
    calls = iter([False, False, True])
    with pytest.raises(InterruptedError):
        importer.read_swarm_setup_file(path, should_cancel=lambda: next(calls))
    assert opened == closed and len(closed) == 1


def test_source_change_during_read_is_rejected(tmp_path, monkeypatch):
    path = _export(tmp_path, {"prompt": "portrait"})
    real_read = importer.os.read
    changed = False

    def change_after_read(descriptor, count):
        nonlocal changed
        block = real_read(descriptor, count)
        if not changed:
            changed = True
            with path.open("ab") as stream:
                stream.write(b" ")
        return block

    monkeypatch.setattr(importer.os, "read", change_after_read)
    with pytest.raises(ValueError, match="changed while reading"):
        importer.read_swarm_setup_file(path)


def _composition_review(tmp_path, entries):
    path = tmp_path / "composition.json"
    path.write_text(json.dumps({key: {"title": key, "param_map": params}
                               for key, params in entries.items()}), encoding="utf-8")
    return importer.read_swarm_setup_file(path)


def test_composition_keeps_literal_order_and_requires_every_conflict(tmp_path):
    review = _composition_review(tmp_path, {
        "Character": {"prompt": "red hair", "steps": "20", "cfgscale": "5", "sampler": "euler"},
        "Style": {"prompt": "oil painting", "steps": "30", "cfgscale": "7", "sampler": "dpm"},
        "Shared": {"scheduler": "normal"},
    })
    keys = ["Style", "Character", "Shared"]
    inspected = importer.inspect_swarm_setup_composition(review, keys)
    assert inspected["positive_prompt"] == "oil painting, red hair"
    assert set(inspected["conflicts"]) == {"steps", "cfg_scale", "sampler"}
    assert inspected["conflicts"]["steps"] == [{"key": "Style", "value": 30}, {"key": "Character", "value": 20}]
    for choices in ({}, {"steps": "Style"}, {"steps": "Style", "cfg_scale": "Style", "sampler": "Style", "scheduler": "Shared"}):
        with pytest.raises(ValueError, match="every conflicting field"):
            importer.compose_swarm_setup_presets(review, keys, choices)
    choices = {"steps": "Style", "cfg_scale": "Character", "sampler": "Style"}
    result = importer.compose_swarm_setup_presets(review, keys, choices)
    assert result["settings"] == {"steps": 30, "cfg_scale": 5.0, "sampler": "dpm", "scheduler": "normal"}
    assert result["negative_prompt"] is None and result["negative_prompt_state"] == "absent"
    choices["steps"] = "Shared"
    with pytest.raises(ValueError, match="contributing"):
        importer.compose_swarm_setup_presets(review, keys, choices)


def test_composition_equal_values_need_no_choice_and_size_stays_paired(tmp_path):
    review = _composition_review(tmp_path, {
        "A": {"width": "1024", "height": "768", "steps": "20"},
        "B": {"width": "768", "height": "1024", "steps": "20"},
        "Half": {"width": "2048"},
    })
    inspected = importer.inspect_swarm_setup_composition(review, ["A", "B", "Half"])
    assert set(inspected["conflicts"]) == {"size"}
    assert inspected["held_fields"][0]["preset_key"] == "Half"
    assert importer.compose_swarm_setup_presets(review, ["A", "B", "Half"], {"size": "B"})["settings"] == {
        "steps": 20, "width": 768, "height": 1024}


def test_composition_negative_blank_is_explicit_and_absence_contributes_nothing(tmp_path):
    review = _composition_review(tmp_path, {"Absent": {}, "Blank": {"negativeprompt": ""},
                                         "Text": {"negativeprompt": "blur"}})
    assert importer.compose_swarm_setup_presets(review, ["Absent", "Blank"], {})["negative_prompt"] == ""
    assert importer.compose_swarm_setup_presets(review, ["Absent"], {})["negative_prompt"] is None
    keys = ["Absent", "Blank", "Text"]
    assert [option["key"] for option in importer.inspect_swarm_setup_composition(review, keys)["conflicts"]["negative_prompt"]] == ["Blank", "Text"]
    assert importer.compose_swarm_setup_presets(review, keys, {"negative_prompt": "Blank"})["negative_prompt"] == ""
    assert importer.compose_swarm_setup_presets(review, keys, {"negative_prompt": "Text"})["negative_prompt"] == "blur"


def test_composition_never_interprets_dynamic_resources_or_task_fields(tmp_path, monkeypatch):
    review = _composition_review(tmp_path, {
        "Held": {"prompt": "{value}", "negativeprompt": "(blur:1.2)", "model": "model.safetensors",
                 "loras": "style", "initimage": "private.png", "initimagestrength": "0.4"},
        "Literal": {"prompt": "portrait", "steps": "25"},
    })
    monkeypatch.setattr(importer.os, "open", lambda *a, **kw: pytest.fail("composition read a file"))
    result = importer.compose_swarm_setup_presets(review, ["Held", "Literal"], {})
    assert result["positive_prompt"] == "portrait" and result["settings"] == {"steps": 25}
    assert result["negative_prompt"] is None and result["negative_prompt_state"] == "held"
    evidence = importer.composed_swarm_setup_evidence(review, ["Held", "Literal"], {})
    assert len(evidence["held_fields"]) == 6
    assert evidence["selected_presets"][0]["row"]["param_map"]["initimage"] == "private.png"


@pytest.mark.parametrize("keys", [[], ["A", "A"], "A", ["Missing"], [str(i) for i in range(9)]])
def test_composition_rejects_invalid_selection(tmp_path, keys):
    review = _composition_review(tmp_path, {"A": {"prompt": "portrait"}})
    with pytest.raises(ValueError):
        importer.inspect_swarm_setup_composition(review, keys)


def test_composition_combined_prompt_limit_includes_separator(tmp_path):
    review = _composition_review(tmp_path, {"A": {"prompt": "a" * 2047}, "B": {"prompt": "b" * 2047},
                                         "C": {"prompt": "c" * 2048}})
    assert len(importer.compose_swarm_setup_presets(review, ["A", "B"], {})["positive_prompt"]) == 4096
    with pytest.raises(ValueError, match="4096"):
        importer.inspect_swarm_setup_composition(review, ["A", "C"])


def test_composition_evidence_rederives_order_decisions_and_holds(tmp_path):
    review = _composition_review(tmp_path, {"A": {"prompt": "one", "steps": "20", "seed": "42"},
                                         "B": {"prompt": "two", "steps": "30"},
                                         "Unselected": {"prompt": "not retained"}})
    evidence = importer.composed_swarm_setup_evidence(review, ["B", "A"], {"steps": "A"})
    assert importer.validate_swarm_setup_evidence(evidence) == evidence
    assert [item["key"] for item in evidence["selected_presets"]] == ["B", "A"]
    assert "Unselected" not in json.dumps(evidence)
    assert "path" not in evidence and evidence["source_sha256"] == review.source_sha256
    tampered = []
    changed = deepcopy(evidence); changed["selected_presets"].reverse(); tampered.append(changed)
    changed = deepcopy(evidence); changed["choices"]["steps"] = "B"; tampered.append(changed)
    changed = deepcopy(evidence); changed["held_fields"] = []; tampered.append(changed)
    changed = deepcopy(evidence); changed["mapped"]["settings"]["steps"] = 99; tampered.append(changed)
    changed = deepcopy(evidence); changed["mapped"]["settings"]["steps"] = 20.0; tampered.append(changed)
    changed = deepcopy(evidence); changed["selected_presets"][0]["row"]["param_map"]["prompt"] = "changed"; tampered.append(changed)
    changed = deepcopy(evidence); changed["extra"] = True; tampered.append(changed)
    for changed in tampered:
        with pytest.raises(ValueError):
            importer.validate_swarm_setup_evidence(changed)
    # Existing single-source evidence retains its format and validation.
    single = importer.selected_swarm_setup_evidence(review, "A")
    assert single["source_kind"] == "swarmui_preset_file"
    assert importer.validate_swarm_setup_evidence(single) == single


def test_composition_evidence_limit_and_publication_recheck_remain_separate(tmp_path, monkeypatch):
    review = _composition_review(tmp_path, {"A": {"prompt": "one"}, "B": {"prompt": "two"}})
    evidence = importer.composed_swarm_setup_evidence(review, ["A", "B"], {})
    monkeypatch.setattr(importer, "MAX_IMPORT_EVIDENCE_BYTES", 100)
    with pytest.raises(ValueError, match="local limit"):
        importer.validate_swarm_setup_evidence(evidence)
    monkeypatch.undo()
    review.path.write_text("changed", encoding="utf-8")
    # Retained evidence is inspectable without original media. Saving still
    # requires the caller's existing exact-source publication guard.
    assert importer.validate_swarm_setup_evidence(evidence) == evidence
    with pytest.raises(ValueError, match="changed after review"):
        importer.recheck_swarm_setup_file(review)


def test_composition_evidence_sorted_json_roundtrip_preserves_exact_held_multiset(tmp_path):
    review = _composition_review(tmp_path, {
        "A": {"prompt": "portrait", "seed": "42", "model": "first", "loras": "style"},
        "B": {"prompt": "painting", "seed": "42", "model": "second"},
    })
    evidence = importer.composed_swarm_setup_evidence(review, ["A", "B"], {})
    restored = json.loads(json.dumps(evidence, sort_keys=True))
    assert importer.validate_swarm_setup_evidence(restored) == restored
    restored["held_fields"].reverse()
    assert importer.validate_swarm_setup_evidence(restored) == restored
    changed = deepcopy(restored)
    changed["held_fields"][0]["preset_key"] = "A"
    with pytest.raises(ValueError, match="held fields differ"):
        importer.validate_swarm_setup_evidence(changed)
    changed = deepcopy(restored)
    changed["held_fields"].append(deepcopy(changed["held_fields"][0]))
    with pytest.raises(ValueError, match="held fields differ"):
        importer.validate_swarm_setup_evidence(changed)
    changed = deepcopy(restored)
    changed["held_fields"][0]["value"] = {"unexpected": "object"}
    with pytest.raises(ValueError, match="held fields are invalid"):
        importer.validate_swarm_setup_evidence(changed)


def test_import_evidence_nested_unknown_metadata_survives_sorted_storage(tmp_path):
    path = _export(tmp_path, {"prompt": "portrait", "source.arbitrary": "not JSON"},
                   future={"z": 1, "a": {"y": 2, "b": 3}})
    review = importer.read_swarm_setup_file(path)
    for evidence in (importer.selected_swarm_setup_evidence(review, "Example"),
                     importer.composed_swarm_setup_evidence(review, ["Example"], {})):
        restored = json.loads(json.dumps(evidence, sort_keys=True))
        assert importer.validate_swarm_setup_evidence(restored) == restored
        changed = deepcopy(restored)
        next(item for item in changed["held_fields"] if item["field"] == "source.future")["value"] = '{"z": 1, "a": {"y": 99, "b": 3}}'
        with pytest.raises(ValueError, match="differ"):
            importer.validate_swarm_setup_evidence(changed)
