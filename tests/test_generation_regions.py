"""Literal regional syntax and exact-canvas authority, without a runtime."""
from copy import deepcopy

import pytest

from core.generation_regions import (empty_region_spec, render_region_prompt,
    validate_region_spec)


def region(x, y, width, height, prompt, strength=1):
    return dict(x=x, y=y, width=width, height=height,
                prompt=prompt, strength=strength)


def test_two_rectangles_render_deterministically_and_preserve_global_text():
    spec = empty_region_spec(1024, 768)
    spec["regions"] = [region(0, 0, .5, 1, "blue sky", .75),
                       region(.5, 0, .5, 1, "red ground", .5)]
    original = deepcopy(spec)
    global_prompt = "Wide landscape, daylight  "
    rendered = render_region_prompt(global_prompt, spec, width=1024, height=768)
    assert rendered == ("Wide landscape, daylight   "
        "<region:0.0,0.0,0.5,1.0,0.75>blue sky<region:end> "
        "<region:0.5,0.0,0.5,1.0,0.5>red ground<region:end>")
    assert spec == original
    assert validate_region_spec(spec, width=1024, height=768) is not spec


def test_empty_spec_preserves_existing_global_prompt_and_canvas_is_exact():
    spec = empty_region_spec(512, 512)
    assert render_region_prompt("existing <raw> text", spec, width=512, height=512) == "existing <raw> text"
    with pytest.raises(ValueError, match="canvas changed"):
        validate_region_spec(spec, width=768, height=512)


@pytest.mark.parametrize("changed, message", [
    ({"x": float("nan")}, "finite"),
    ({"width": float("inf")}, "finite"),
    ({"strength": True}, "finite"),
    ({"width": 0}, "normalized"),
    ({"x": .8, "width": .3}, "beyond"),
    ({"prompt": "<region:0,0,1,1>injected"}, "literal"),
    ({"prompt": "embedding:unsafe"}, "literal"),
])
def test_invalid_region_values_and_markup_are_rejected(changed, message):
    spec = empty_region_spec(512, 512)
    spec["regions"] = [region(.1, .1, .3, .3, "ordinary text") | changed]
    with pytest.raises(ValueError, match=message):
        validate_region_spec(spec, width=512, height=512)


def test_overlap_count_and_global_markup_are_rejected():
    spec = empty_region_spec(512, 512)
    spec["regions"] = [region(.1, .1, .5, .5, "first"),
                       region(.4, .4, .3, .3, "second")]
    with pytest.raises(ValueError, match="overlap"):
        validate_region_spec(spec, width=512, height=512)
    spec["regions"][1]["x"] = .6
    assert validate_region_spec(spec, width=512, height=512)["regions"][1]["x"] == .6
    with pytest.raises(ValueError, match="literal"):
        render_region_prompt("embedding:raw", spec, width=512, height=512)
    spec["regions"].append(region(0, .7, .1, .1, "third"))
    with pytest.raises(ValueError, match="no more than two"):
        validate_region_spec(spec, width=512, height=512)


def test_unknown_fields_bool_schema_tiny_rectangles_and_long_global_text_are_rejected():
    spec = empty_region_spec(512, 512)
    for changed, message in (({"future": True}, "fields"),
                             ({"schema_version": True}, "version")):
        with pytest.raises(ValueError, match=message):
            validate_region_spec(spec | changed, width=512, height=512)
    extra_canvas = deepcopy(spec)
    extra_canvas["base_canvas"]["future"] = 1
    with pytest.raises(ValueError, match="canvas fields"):
        validate_region_spec(extra_canvas, width=512, height=512)
    bool_canvas = empty_region_spec(1, 1)
    bool_canvas["base_canvas"]["width"] = True
    with pytest.raises(ValueError, match="canvas changed"):
        validate_region_spec(bool_canvas, width=1, height=1)
    spec["regions"] = [region(.1, .1, .0001, .5, "too thin")]
    with pytest.raises(ValueError, match="one canvas pixel"):
        validate_region_spec(spec, width=512, height=512)
    spec["regions"][0]["width"] = .2
    spec["regions"][0]["unknown"] = True
    with pytest.raises(ValueError, match="unsupported fields"):
        validate_region_spec(spec, width=512, height=512)
    with pytest.raises(ValueError, match="bounded text"):
        render_region_prompt("x" * 16385, empty_region_spec(512, 512), width=512, height=512)
