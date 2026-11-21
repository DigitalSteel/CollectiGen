"""Synthetic contract tests; no CollectiGen services, image files, or model loads."""
from copy import deepcopy
from dataclasses import replace
import importlib.util
from pathlib import Path
import sys

import pytest

MODULE_PATH = Path(__file__).resolve().parents[1] / "core" / "generation_prompt_profiles.py"
spec = importlib.util.spec_from_file_location("candidate_generation_prompt_profiles", MODULE_PATH)
p = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = p
spec.loader.exec_module(p)


def analysis():
    return {"schema_version": 1, "image_sha256": "1" * 64,
            "analysis_model_id": "synthetic-description-engine", "future_field": {"retain": [7]},
            "parts": [{"id": "scene-1", "kind": "scene", "origin": "inferred",
                       "reviewed": True, "selected": True, "text": 'A café sign reading "OPEN"',
                       "evidence": {"uncertain": True}},
                      {"id": "style-1", "kind": "style", "origin": "user_authored",
                       "reviewed": True, "selected": True, "text": "Watercolor, vivid colors"},
                      {"id": "unreviewed", "kind": "other", "origin": "inferred",
                       "reviewed": False, "selected": False, "text": "Unsupported identity"}]}


def target(profile_id="sdxl-base-1.0", digest="2" * 64, adapter=None):
    profile = next(item for item in p.PROFILES if item.id == profile_id)
    return {"model_id": profile.model_id, "variant": profile.variant, "checkpoint_sha256": digest,
            "adapter_id": adapter or profile.adapter_scope, "future_target": {"keep": True}}


def test_switch_projects_without_io_and_preserves_authorities_and_edits(monkeypatch):
    source = analysis()
    raw = {"positive_prompt": "EXACT recorded prompt", "unknown_generator_field": [42]}
    original = deepcopy((source, raw))
    def forbid(*args, **kwargs):
        pytest.fail("Pure projection attempted file access")
    monkeypatch.setattr("builtins.open", forbid)
    first = p.render_prompt(source, target(), "sdxl-base-1.0", recorded_metadata=raw, guidance_active=True)
    edited = p.edit_output(p.edit_output(first, "positive", "User text, KEEP Case"), "negative", "blur")
    other = p.switch_target(edited, target("zimage-turbo", "3" * 64), "zimage-turbo")
    assert other["outputs"]["positive"] == 'A café sign reading "OPEN"\n\nWatercolor, vivid colors'
    restored = p.switch_target(other, target(), "sdxl-base-1.0", guidance_active=True)
    assert restored["outputs"] == {"positive": "User text, KEEP Case", "negative": "blur"}
    assert restored["analysis"] == source
    assert restored["recorded_metadata"] == raw
    assert restored["analysis_digest"] == first["analysis_digest"] == other["analysis_digest"]
    assert (source, raw) == original
    assert "Unsupported identity" not in other["outputs"]["positive"]
    assert first["outputs"]["positive"] != edited["outputs"]["positive"]


@pytest.mark.parametrize("profile_id,guidance,expected", [
    ("sdxl-base-1.0", True, True), ("sdxl-base-1.0", False, False),
    ("sdxl-base-1.0", None, False), ("anima-base", None, False),
    ("anima-aesthetic", None, False), ("krea2-raw", True, False),
    ("krea2-turbo", False, False), ("zimage-base", True, True),
    ("zimage-base", False, False), ("zimage-turbo", True, False)])
def test_negative_policy_retains_text_and_requires_effective_support(profile_id, guidance, expected):
    draft = p.edit_output(p.render_prompt(analysis(), target(profile_id), profile_id,
                                        guidance_active=guidance), "negative", "PRIVATE retained negative")
    assert draft["negative_usable"] is expected
    assert draft["outputs"]["negative"] == "PRIVATE retained negative"
    exported = p.plain_text_export(draft).decode("utf-8")
    if expected:
        assert p.text_for_copy(draft, "negative") == "PRIVATE retained negative"
        assert "PRIVATE retained negative" in exported
    else:
        assert p.text_for_copy(draft, "negative") == "PRIVATE retained negative"
        assert "PRIVATE retained negative" in exported
        assert "Manual transfer warning" in exported
    assert "EXACT recorded" not in exported


def test_adapter_and_checkpoint_bound_override():
    base = next(item for item in p.PROFILES if item.id == "krea2-raw")
    selected = target("krea2-raw", adapter="synthetic-reviewed-krea-adapter")
    override = replace(base, version=2, adapter_scope=selected["adapter_id"], negative="conditional",
                       override_checkpoint_sha256=selected["checkpoint_sha256"])
    draft = p.render_prompt(analysis(), selected, base.id, override=override, guidance_active=True)
    assert draft["negative_usable"] is True
    with pytest.raises(ValueError, match="exact checkpoint"):
        p.render_prompt(analysis(), target("krea2-raw", "3" * 64), base.id, override=override)
    different_adapter = dict(selected, adapter_id="unqualified")
    held = p.render_prompt(analysis(), different_adapter, base.id, override=override, guidance_active=True)
    assert held["negative_capability"] == "unknown"
    assert not held["negative_usable"]
    with pytest.raises(ValueError, match="new version"):
        p.render_prompt(analysis(), selected, base.id, override=replace(override, version=True))


def test_same_family_or_same_filename_does_not_qualify_checkpoint():
    selected = target()
    selected["model_id"] = "synthetic-sdxl-finetune"
    with pytest.raises(ValueError, match="does not match"):
        p.render_prompt(analysis(), selected, "sdxl-base-1.0")
    with pytest.raises(ValueError, match="SHA256"):
        p.render_prompt(analysis(), dict(target(), checkpoint_sha256="model.safetensors"), "sdxl-base-1.0")
    with pytest.raises(ValueError, match="Unknown"):
        p.render_prompt(analysis(), target(), "zimage-omni")


def test_empty_edit_is_preserved_and_other_checkpoint_edits_are_independent():
    first = p.edit_output(p.render_prompt(analysis(), target(), "sdxl-base-1.0"), "positive", "")
    other = p.switch_target(first, target(digest="4" * 64), "sdxl-base-1.0")
    assert other["outputs"]["positive"]
    assert p.switch_target(other, target(), "sdxl-base-1.0")["outputs"]["positive"] == ""


@pytest.mark.parametrize("profile_id", [item.id for item in p.PROFILES])
def test_deterministic_no_prefix_invention_or_lexical_rewriting(profile_id):
    source = analysis()
    one = p.render_prompt(source, target(profile_id), profile_id)
    assert one == p.render_prompt(source, target(profile_id), profile_id)
    assert 'A café sign reading "OPEN"' in one["outputs"]["positive"]
    assert "Watercolor, vivid colors" in one["outputs"]["positive"]
    assert "score_" not in one["outputs"]["positive"]
    assert one["analysis"]["future_field"] == {"retain": [7]}


@pytest.mark.parametrize("mutate", [
    lambda a: a.update(schema_version=True), lambda a: a.update(schema_version=99),
    lambda a: a["parts"][0].update(reviewed=False),
    lambda a: a["parts"][0].update(selected="yes"),
    lambda a: a["parts"][0].update(kind=[]),
    lambda a: a["parts"][0].update(text="bad\x00text"),
    lambda a: a["parts"].append(deepcopy(a["parts"][0])),
    lambda a: a.update(future_field=float("nan")),
    lambda a: a["parts"][0].update(text="é" * p.MAX_PROMPT),
    lambda a: a.update(future_field="x" * p.MAX_BYTES),
])
def test_invalid_unreviewed_or_unbounded_analysis_fails_before_projection(mutate):
    source = analysis()
    mutate(source)
    with pytest.raises(ValueError):
        p.render_prompt(source, target(), "sdxl-base-1.0")


def test_guidance_change_reassesses_capability_without_losing_negative():
    first = p.edit_output(p.render_prompt(analysis(), target(), "sdxl-base-1.0",
                                         guidance_active=True), "negative", "blur")
    changed = p.switch_target(first, target(), "sdxl-base-1.0", guidance_active=False)
    assert changed["outputs"]["negative"] == "blur"
    assert not changed["negative_usable"]
    assert changed["analysis_digest"] == first["analysis_digest"]


@pytest.mark.parametrize("change", [
    {"schema_version": 99}, {"negative_usable": "false"}, {"outputs": {"positive": 4}},
    {"authority": "recorded_generation_metadata"},
])
def test_copy_and_edit_reject_incompatible_retained_drafts(change):
    draft = p.render_prompt(analysis(), target(), "sdxl-base-1.0")
    draft.update(change)
    with pytest.raises(ValueError):
        p.text_for_copy(draft)
    with pytest.raises(ValueError):
        p.edit_output(draft, "positive", "edit")


@pytest.mark.parametrize("guidance", [None, False, True])
def test_anima_documented_model_support_never_certifies_arbitrary_adapter(guidance):
    draft = p.render_prompt(analysis(), target("anima-base", adapter="arbitrary"), "anima-base", guidance_active=guidance)
    assert draft["negative_model_support"] == "supported"
    assert draft["negative_capability"] == "unknown"
    assert not draft["negative_execution_eligible"]


def test_supported_override_requires_active_guidance_and_manual_transfer_is_independent():
    base = next(item for item in p.PROFILES if item.id == "anima-base")
    selected = target(base.id, adapter="reviewed-adapter")
    override = replace(base, version=2, adapter_scope="reviewed-adapter", override_checkpoint_sha256=selected["checkpoint_sha256"])
    draft = p.edit_output(p.render_prompt(analysis(), selected, base.id, override=override, guidance_active=False), "negative", "Authored negative")
    assert draft["negative_capability"] == "supported"
    assert not draft["negative_execution_eligible"]
    assert p.text_for_copy(draft, "negative") == "Authored negative"
    assert b"Authored negative" in p.plain_text_export(draft)


def test_custom_profile_a_b_a_and_json_reopen_retains_profile_versions_and_edits():
    import json
    base = next(item for item in p.PROFILES if item.id == "krea2-raw")
    first_target = target(base.id, adapter="reviewed-adapter")
    second_target = target(base.id, digest="3" * 64, adapter="reviewed-adapter")
    override_a = replace(base, version=2, layout="phrases", adapter_scope="reviewed-adapter", negative="conditional",
                         override_checkpoint_sha256=first_target["checkpoint_sha256"])
    override_b = replace(base, version=3, adapter_scope="reviewed-adapter", negative="supported",
                         override_checkpoint_sha256=second_target["checkpoint_sha256"])
    first = p.edit_output(p.render_prompt(analysis(), first_target, base.id, override=override_a), "positive", "Authored A")
    second = p.edit_output(p.switch_target(first, second_target, base.id, override=override_b), "negative", "Authored B negative")
    reopened = json.loads(json.dumps(second))
    restored = p.switch_target(reopened, first_target, base.id)
    assert restored["profile"]["version"] == 2
    assert restored["profile"]["layout"] == "phrases"
    assert restored["outputs"]["positive"] == "Authored A"
    restored_b = p.switch_target(restored, second_target, base.id)
    assert restored_b["profile"]["version"] == 3
    assert restored_b["outputs"]["negative"] == "Authored B negative"
    newer = replace(override_a, version=4)
    updated = p.switch_target(restored_b, first_target, base.id, override=newer)
    selection = next(v for k,v in updated["profile_selections"].items() if first_target["checkpoint_sha256"] in k)
    assert set(selection["versions"]) == {"2", "4"}
    old_again = p.switch_target(updated, first_target, base.id, override=override_a)
    assert old_again["outputs"]["positive"] == "Authored A"



def test_retained_override_version_cannot_silently_change_rules():
    base = next(item for item in p.PROFILES if item.id == "krea2-raw")
    selected = target(base.id)
    override = replace(base, version=2, override_checkpoint_sha256=selected["checkpoint_sha256"])
    draft = p.render_prompt(analysis(), selected, base.id, override=override)
    with pytest.raises(ValueError, match="cannot change rules"):
        p.switch_target(draft, selected, base.id, override=replace(override, layout="phrases"))



@pytest.mark.parametrize("profile", p.PROFILES)
def test_explicit_guide_only_projection_has_no_checkpoint_or_execution_qualification(profile):
    selected = {"mode":"guide-only", "model_id":profile.model_id, "variant":profile.variant,
                "adapter_id":"manual-guide-only"}
    draft = p.render_prompt(analysis(), selected, profile.id, guidance_active=True)
    assert "checkpoint_sha256" not in draft["target"]
    assert not draft["negative_execution_eligible"]
    assert draft["negative_capability"] == "unknown"
    assert 'A café sign reading "OPEN"' in draft["outputs"]["positive"]
    edited = p.edit_output(draft, "negative", "Authored manual negative")
    assert p.text_for_copy(edited, "negative") == "Authored manual negative"
    assert b"Authored manual negative" in p.plain_text_export(edited)
    assert "guide-only" in draft["edit_key"]


def test_guide_only_cannot_supply_fake_checkpoint_or_runtime_adapter():
    profile = p.PROFILES[0]
    selected = {"mode":"guide-only", "model_id":profile.model_id, "variant":profile.variant,
                "adapter_id":"manual-guide-only"}
    for change in ({"checkpoint_sha256":"0"*64}, {"adapter_id":"diffusers-sdxl"}):
        with pytest.raises(ValueError, match="no checkpoint"):
            p.render_prompt(analysis(), dict(selected, **change), profile.id)
