from hashlib import sha256
from io import BytesIO

from PIL import Image
import pytest

from core.generation_masks import composite_masked_result
from core.generation_outpainting import CanvasExpansion, expanded_canvas


def source():
    out = BytesIO(); Image.new("RGB", (64, 48), "navy").save(out, format="PNG")
    return out.getvalue()


def test_canvas_expansion_retains_every_source_pixel_at_exact_offset():
    raw = source()
    expansion = CanvasExpansion(sha256(raw).hexdigest(), 64, 48, left=8, top=16, right=24, bottom=8)
    assert CanvasExpansion.from_dict(expansion.to_dict()) == expansion
    prepared = expanded_canvas(raw, expansion)
    output = BytesIO(); Image.new("RGB", (96, 72), "red").save(output, format="PNG")
    composed = Image.open(BytesIO(composite_masked_result(prepared["source_png"], output.getvalue(), prepared["mask"]))).convert("RGB")
    assert composed.size == (96, 72)
    assert composed.crop((8, 16, 72, 64)).tobytes() == Image.open(BytesIO(raw)).tobytes()
    assert composed.getpixel((0, 0)) == (255, 0, 0)


@pytest.mark.parametrize("changes", [{}, {"left": -1}, {"left": 1025}, {"left": 3}, {"left": True}, {"left": 8, "fill": "unknown"}])
def test_invalid_canvas_never_changes_source(changes):
    raw = source()
    with pytest.raises(ValueError):
        CanvasExpansion(sha256(raw).hexdigest(), 64, 48, **changes)


def test_canvas_rejects_changed_source_and_future_fields():
    raw = source()
    expansion = CanvasExpansion(sha256(raw).hexdigest(), 64, 48, left=8)
    with pytest.raises(ValueError, match="source changed"):
        expanded_canvas(raw + b"changed", expansion)
    with pytest.raises(ValueError, match="unsupported fields"):
        CanvasExpansion.from_dict({**expansion.to_dict(), "future": True})
