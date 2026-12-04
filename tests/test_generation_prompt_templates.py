import pytest

from core.generation_prompt_templates import (PromptPreset,
    preview_preset_application, resolve_prompts)


def preset():
    return PromptPreset.from_dict({
        "schema_version": 1, "preset_id": "portrait_v1", "name": "Portrait",
        "positive_prompt": "detailed <wildcard:lighting>",
        "negative_prompt": "blur",
        "settings": {"steps": 30, "cfg_scale": 7.5, "future_setting": {"mode": "retain"}},
        "future_field": {"author": "user", "revision": 2},
    })


def test_preset_roundtrip_preserves_unknown_fields_and_content_hash():
    original = preset()
    saved = original.to_dict()
    assert saved["future_field"] == {"author": "user", "revision": 2}
    assert saved["settings"]["future_setting"] == {"mode": "retain"}
    assert PromptPreset.from_dict(saved) == original
    assert PromptPreset.from_dict(saved).content_sha256 == original.content_sha256
    saved["name"] = "Other"
    assert PromptPreset.from_dict(saved).content_sha256 != original.content_sha256


def test_preview_prompts_are_explicit_and_settings_remain_pinned_unless_selected():
    current = {"positive_prompt": "old scene", "negative_prompt": "grain",
               "steps": 18, "cfg_scale": 4.5, "model": "pinned model"}
    preview = preview_preset_application(preset(), current,
        positive_mode="append", negative_mode="replace")
    proposed = preview["proposed_request"]
    assert proposed["positive_prompt"] == "old scene, detailed <wildcard:lighting>"
    assert proposed["negative_prompt"] == "blur"
    assert proposed["steps"] == 18 and proposed["cfg_scale"] == 4.5
    assert proposed["model"] == "pinned model"
    assert set(preview["skipped_settings"]) == {"steps", "cfg_scale", "future_setting"}
    selected = preview_preset_application(preset(), current,
        positive_mode="keep", negative_mode="keep", setting_keys=("steps",))
    assert selected["proposed_request"]["steps"] == 30
    assert selected["proposed_request"]["cfg_scale"] == 4.5
    assert set(selected["changes"]) == {"steps"}
    with pytest.raises(ValueError, match="supported preset settings"):
        preview_preset_application(preset(), current, positive_mode="keep",
                                   negative_mode="keep", setting_keys=("future_setting",))


def test_resolution_is_seeded_and_retains_authored_resolved_and_provenance():
    catalog = {"lighting": ["soft", "hard"], "color": ["red", "blue"]}
    positive = "portrait, <wildcard:lighting>, <wildcard:color>"
    negative = "no <wildcard:color>"
    one = resolve_prompts(positive, negative, catalog, seed=17, preset=preset())
    two = resolve_prompts(positive, negative, catalog, seed=17, preset=preset())
    assert one == two
    assert one["authored_positive_prompt"] == positive
    assert one["authored_negative_prompt"] == negative
    assert "<wildcard:" not in one["resolved_positive_prompt"]
    assert "<wildcard:" not in one["resolved_negative_prompt"]
    assert [entry["name"] for entry in one["resolved_tokens"]] == [
        "lighting", "color", "color"]
    assert one["preset_sha256"] == preset().content_sha256
    changed = resolve_prompts(positive, negative, {**catalog, "color": ["red"]}, seed=17)
    assert changed["catalog_sha256"] != one["catalog_sha256"]


def test_nested_expansion_records_choices_and_rejects_missing_cycle_or_malformed():
    resolved = resolve_prompts("<wildcard:scene>", "", {
        "scene": ["forest in <wildcard:season>"], "season": ["winter"]}, seed=1)
    assert resolved["resolved_positive_prompt"] == "forest in winter"
    assert [row["name"] for row in resolved["resolved_tokens"]] == ["scene", "season"]
    with pytest.raises(ValueError, match="missing"):
        resolve_prompts("<wildcard:missing>", "", {}, seed=1)
    with pytest.raises(ValueError, match="cycle"):
        resolve_prompts("<wildcard:a>", "", {"a": ["<wildcard:b>"],
                                            "b": ["<wildcard:a>"]}, seed=1)
    with pytest.raises(ValueError, match="incomplete or malformed"):
        resolve_prompts("<wildcard:unfinished", "", {}, seed=1)


def test_expansion_limits_fail_without_partial_result():
    catalog = {f"n{i}": [f"<wildcard:n{i + 1}>"] for i in range(9)}
    catalog["n9"] = ["done"]
    with pytest.raises(ValueError, match="depth or count"):
        resolve_prompts("<wildcard:n0>", "", catalog, seed=1)
    with pytest.raises(ValueError, match="depth or count"):
        resolve_prompts(" ".join("<wildcard:a>" for _ in range(129)), "",
                        {"a": ["x"]}, seed=1)
    with pytest.raises(ValueError, match="supported prompt size"):
        resolve_prompts(" ".join("<wildcard:a>" for _ in range(17)), "",
                        {"a": ["x" * 4096]}, seed=1)


@pytest.mark.parametrize("seed", [-1, 2**64, True, None])
def test_seed_must_be_explicit_bounded_integer(seed):
    with pytest.raises(ValueError, match="seed"):
        resolve_prompts("hello", "", {}, seed=seed)


def test_future_preset_roundtrips_but_cannot_apply_or_resolve():
    saved = preset().to_dict()
    saved["schema_version"] = 3
    future = PromptPreset.from_dict(saved)
    assert future.to_dict() == saved
    with pytest.raises(ValueError, match="version"):
        preview_preset_application(future, {}, positive_mode="keep", negative_mode="keep")
    with pytest.raises(ValueError, match="version"):
        resolve_prompts("", "", {}, seed=1, preset=future)


def imported(positive="before {value} after", negative="", held=()):
    from core.generation_prompt_templates import imported_prompt_kind
    return PromptPreset.from_dict({"schema_version": 2, "preset_id": "imported", "name": "Imported",
        "positive_prompt": positive, "negative_prompt": negative, "settings": {"steps": 25},
        "import_semantics": {"version": 1, "sides": {"positive_prompt": imported_prompt_kind(positive),
            "negative_prompt": "absent"}, "held_fields": list(held)}})


def test_imported_compose_preserves_whitespace_and_kept_prompt_without_expansion():
    from core.generation_prompt_templates import preset_application_options
    source = imported()
    assert preset_application_options(source)["positive_prompt_modes"] == ("keep", "compose")
    current = {"positive_prompt": "  exact text  ", "negative_prompt": "<wildcard:existing>", "steps": 12,
               "model": "unchanged", "resources": [{"id": "kept"}]}
    preview = preview_preset_application(source, current, positive_mode="compose", negative_mode="keep", setting_keys=["steps"])
    assert preview["proposed_request"]["positive_prompt"] == "before   exact text   after"
    assert preview["proposed_request"]["resources"] == current["resources"]
    result = resolve_prompts(preview["authored_positive_prompt"], preview["authored_negative_prompt"],
        {"existing": ["must not expand"]}, seed=17, preset=source)
    assert result["resolved_negative_prompt"] == "<wildcard:existing>"
    assert result["resolved_tokens"] == [] and result["catalog_applied"] is False


@pytest.mark.parametrize("text", ["<region:x>", "{value}", "$&", "$$", "$`", "$'", "[a:b:0.5]"])
def test_imported_composition_holds_unsupported_current_semantics(text):
    with pytest.raises(ValueError):
        preview_preset_application(imported(), {"positive_prompt": text}, positive_mode="compose", negative_mode="keep")


def test_held_fields_require_acknowledged_subset_and_cannot_be_applied_or_downgraded():
    source = imported("<wildcard:source>", held=["prompt", "model"])
    with pytest.raises(ValueError, match="acknowledge"):
        preview_preset_application(source, {}, positive_mode="keep", negative_mode="keep", setting_keys=["steps"])
    with pytest.raises(ValueError, match="unsupported"):
        preview_preset_application(source, {}, positive_mode="replace", negative_mode="keep", acknowledged_omissions=True)
    result = preview_preset_application(source, {"positive_prompt": "kept"}, positive_mode="keep", negative_mode="keep",
        setting_keys=["steps"], acknowledged_omissions=True)
    assert result["proposed_request"]["positive_prompt"] == "kept" and result["omitted_fields"] == ("prompt", "model")
    with pytest.raises(ValueError, match="version 2"):
        PromptPreset.from_dict({**source.to_dict(), "schema_version": 1})


def test_malformed_import_mode_is_a_validation_error():
    value = imported().to_dict()
    value["import_semantics"]["sides"]["positive_prompt"] = []
    with pytest.raises(ValueError, match="mode"):
        PromptPreset.from_dict(value)
