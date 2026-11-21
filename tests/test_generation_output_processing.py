import io

import pytest
from PIL import Image

from core.generation_output_processing import render_faithful_resize, validate_faithful_resize


def _plan(base=(64, 64), final=(128, 128)):
    return {"schema_id": "collectigen.output-plan.v1", "kind": "faithful_resize",
            "base_width": base[0], "base_height": base[1],
            "final_width": final[0], "final_height": final[1],
            "filter": "lanczos", "reviewed": True}


def _goal(final=(128, 128)):
    return {"schema_id": "collectigen.output-goal.v1",
            "final_width": final[0], "final_height": final[1]}


def test_faithful_resize_keeps_exact_reviewed_dimensions_and_pixels():
    plan = _plan()
    assert validate_faithful_resize(plan, base_width=64, base_height=64,
        output_goal=_goal()) == plan
    stream = io.BytesIO()
    Image.new("RGBA", (64, 64), (12, 34, 56, 99)).save(stream, format="PNG")
    output = render_faithful_resize(stream.getvalue(), plan)
    with Image.open(io.BytesIO(output)) as image:
        assert image.format == "PNG" and image.size == (128, 128)
        pixel = image.getpixel((64, 64))
        assert all(abs(actual - expected) <= 1 for actual, expected in zip(pixel, (12, 34, 56, 99)))


@pytest.mark.parametrize("change", [
    {"base_width": 72}, {"final_width": 129}, {"final_width": 8192, "final_height": 8192},
    {"reviewed": False}, {"filter": "nearest"}, {"extra": "unknown"},
])
def test_faithful_resize_rejects_stale_unsupported_or_oversized_plan(change):
    with pytest.raises(ValueError):
        validate_faithful_resize({**_plan(), **change}, base_width=64,
            base_height=64, output_goal=_goal())


def test_faithful_resize_rejects_changed_goal_and_raw_shape():
    with pytest.raises(ValueError, match="detail preference"):
        validate_faithful_resize(_plan(), base_width=64, base_height=64,
            output_goal={**_goal(), "detail_preference":"generative"})
    with pytest.raises(ValueError, match="saved output goal"):
        validate_faithful_resize(_plan(), base_width=64, base_height=64,
            output_goal=_goal((256, 256)))
    stream = io.BytesIO()
    Image.new("RGB", (128, 128)).save(stream, format="PNG")
    with pytest.raises(ValueError, match="raw generator image"):
        render_faithful_resize(stream.getvalue(), _plan())
