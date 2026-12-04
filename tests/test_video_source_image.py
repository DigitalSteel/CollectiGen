"""Synthetic source conversion contracts; no filesystem or runtime access."""
from hashlib import sha256
from io import BytesIO

import pytest
from PIL import Image, features

from core.video_source_image import prepare_video_source


def encoded(format_name):
    image = Image.new("RGB", (12, 8), (71, 103, 147))
    output = BytesIO()
    image.save(output, format=format_name)
    return output.getvalue()


def test_png_is_validated_and_kept_byte_identical():
    raw = encoded("PNG")
    result = prepare_video_source(raw, ".png")
    assert result.png_bytes == raw
    assert result.original_sha256 == result.png_sha256 == sha256(raw).hexdigest()
    assert result.recipe == "identity.png.v1"


@pytest.mark.parametrize("suffix,format_name", [(".jpeg", "JPEG"), (".webp", "WEBP")])
def test_non_png_source_is_derived_reproducibly(suffix, format_name):
    if format_name == "WEBP" and not features.check("webp"):
        pytest.skip("Pillow lacks WebP support")
    raw = encoded(format_name)
    first = prepare_video_source(raw, suffix)
    second = prepare_video_source(raw, suffix)
    assert first == second
    assert first.original_sha256 == sha256(raw).hexdigest()
    assert first.png_sha256 == sha256(first.png_bytes).hexdigest()
    assert first.original_sha256 != first.png_sha256
    assert first.lineage()["original_format"] == format_name
    assert first.lineage()["conversion_recipe"].startswith("collectigen.video-source-png.v1")
    with Image.open(BytesIO(first.png_bytes)) as image:
        assert image.format == "PNG" and image.size == (12, 8)


def test_mislabeled_animated_and_oversized_inputs_fail_closed():
    with pytest.raises(ValueError, match="format differs"):
        prepare_video_source(encoded("JPEG"), ".png")
    frames = [Image.new("RGB", (8, 8), color) for color in ("red", "blue")]
    output = BytesIO()
    frames[0].save(output, format="WEBP", save_all=True, append_images=frames[1:], duration=100)
    with pytest.raises(ValueError, match="animated"):
        prepare_video_source(output.getvalue(), ".webp")
    with pytest.raises(ValueError, match="bounded image limit"):
        prepare_video_source(b"a" * (32 * 1024 * 1024 + 1), ".png")


def test_jpeg_exif_orientation_is_explicit_in_derived_pixels():
    image = Image.new("RGB", (12, 8), "red")
    exif = Image.Exif()
    exif[274] = 6  # Rotate 90 degrees clockwise for display.
    output = BytesIO()
    image.save(output, format="JPEG", exif=exif)
    converted = prepare_video_source(output.getvalue(), ".jpg")
    assert converted.original_size == (12, 8)
    assert converted.png_size == (8, 12)
    with Image.open(BytesIO(converted.png_bytes)) as derived:
        assert derived.size == (8, 12)


def test_oriented_png_is_rejected_before_native_preview_can_diverge():
    image = Image.new("RGB", (12, 8), "red")
    exif = Image.Exif()
    exif[274] = 6
    output = BytesIO()
    image.save(output, format="PNG", exif=exif)
    with pytest.raises(ValueError, match="PNG has EXIF orientation"):
        prepare_video_source(output.getvalue(), ".png")
