from io import BytesIO
import json

import pytest
from PIL import Image

from core.generation_masks import (MaskPayload, composite_masked_result,
                                   create_mask_payload, export_mask_document,
                                   import_mask_document, prepare_masked_input,
                                   validate_mask_payload)


def png(image):
    output = BytesIO()
    image.save(output, format="PNG")
    return output.getvalue()


def fixtures():
    source = Image.new("RGB", (9, 9), (11, 20, 31))
    generated = Image.new("RGB", (9, 9), (210, 100, 50))
    mask = Image.new("L", (9, 9), 0)
    for y in range(3, 6):
        for x in range(3, 6):
            mask.putpixel((x, y), 255)
    return png(source), png(generated), png(mask)


def test_mask_payload_roundtrip_binds_full_resolution_source_and_mask():
    source, _, mask = fixtures()
    payload = create_mask_payload(source, mask, feather_px=2)
    assert payload.width == payload.height == 9
    assert payload.operation_version == 1
    assert MaskPayload.from_dict(payload.to_dict()) == payload
    validate_mask_payload(payload, source_bytes=source)
    changed = png(Image.new("RGB", (9, 9), (12, 20, 31)))
    with pytest.raises(ValueError, match="source image no longer matches"):
        validate_mask_payload(payload, source_bytes=changed)


def test_inward_feather_keeps_all_black_mask_source_pixels_exact():
    source, generated, mask = fixtures()
    payload = create_mask_payload(source, mask, feather_px=2)
    result = Image.open(BytesIO(composite_masked_result(source, generated, payload))).convert("RGBA")
    original = Image.open(BytesIO(source)).convert("RGBA")
    painted = Image.open(BytesIO(mask))
    for y in range(9):
        for x in range(9):
            if painted.getpixel((x, y)) == 0:
                assert result.getpixel((x, y)) == original.getpixel((x, y))
    assert result.getpixel((4, 4)) != original.getpixel((4, 4))


def test_mask_validation_holds_wrong_size_mode_empty_and_modified_bytes():
    source, _, mask = fixtures()
    with pytest.raises(ValueError, match="match the full source"):
        create_mask_payload(source, png(Image.new("L", (8, 9), 255)))
    with pytest.raises(ValueError, match="grayscale"):
        create_mask_payload(source, png(Image.new("RGB", (9, 9), (255, 255, 255))))
    with pytest.raises(ValueError, match="Paint at least"):
        create_mask_payload(source, png(Image.new("L", (9, 9), 0)))
    payload = create_mask_payload(source, mask)
    changed = MaskPayload(payload.source_sha256, payload.mask_sha256, 9, 9,
                          payload.mask_png + b"trailing", 0)
    with pytest.raises(ValueError, match="mask bytes changed"):
        validate_mask_payload(changed)


def test_generated_dimensions_must_match_and_composite_is_read_only():
    source, _, mask = fixtures()
    payload = create_mask_payload(source, mask)
    with pytest.raises(ValueError, match="generated result must match"):
        composite_masked_result(source, png(Image.new("RGB", (8, 9))), payload)
    generated = png(Image.new("RGB", (9, 9), (255, 0, 0)))
    output = Image.open(BytesIO(composite_masked_result(source, generated, payload))).convert("RGB")
    assert output.getpixel((4, 4)) == (255, 0, 0)
    assert output.getpixel((0, 0)) == (11, 20, 31)


def test_crop_context_roundtrip_reprojects_raw_crop_into_full_source():
    source, _, mask = fixtures()
    payload = create_mask_payload(source, mask, feather_px=1,
                                  crop_context=True, crop_padding_px=1)
    assert payload.operation_version == 2
    assert payload.crop_region == (2, 2, 7, 7)
    assert MaskPayload.from_dict(payload.to_dict()) == payload
    prepared = prepare_masked_input(source, payload)
    assert (prepared["width"], prepared["height"]) == (5, 5)
    assert Image.open(BytesIO(prepared["mask_png"])).size == (5, 5)
    raw_crop = png(Image.new("RGBA", (5, 5), (255, 0, 0, 255)))
    result = Image.open(BytesIO(composite_masked_result(source, raw_crop, payload))).convert("RGBA")
    original = Image.open(BytesIO(source)).convert("RGBA")
    painted = Image.open(BytesIO(mask))
    for y in range(9):
        for x in range(9):
            if painted.getpixel((x, y)) == 0:
                assert result.getpixel((x, y)) == original.getpixel((x, y))
    assert result.getpixel((4, 4)) != original.getpixel((4, 4))
    with pytest.raises(ValueError, match="crop context"):
        composite_masked_result(source, png(Image.new("RGB", (9, 9))), payload)


def test_crop_context_clips_edges_and_rejects_modified_or_malicious_extents():
    source = png(Image.new("RGB", (9, 9), (1, 2, 3)))
    mask_image = Image.new("L", (9, 9), 0)
    mask_image.putpixel((0, 0), 255)
    payload = create_mask_payload(source, png(mask_image), crop_context=True,
                                  crop_padding_px=3)
    assert payload.crop_region == (0, 0, 4, 4)
    for region in ((-1, 0, 4, 4), (0, 0, 10, 10), (0, 0, 0, 4),
                   (0, 0, 9, 9), (0, 0, True, 4)):
        changed = payload.to_dict()
        changed["crop_region"] = list(region)
        with pytest.raises(ValueError, match="saved mask payload is invalid"):
            MaskPayload.from_dict(changed)
    changed = payload.to_dict()
    changed["crop_padding_px"] = 999999999
    with pytest.raises(ValueError, match="saved mask payload is invalid"):
        MaskPayload.from_dict(changed)
    with pytest.raises(ValueError, match="source image no longer matches"):
        prepare_masked_input(png(Image.new("RGB", (9, 9), (2, 2, 3))), payload)


def test_legacy_payload_stays_v1_without_crop_fields():
    source, _, mask = fixtures()
    payload = create_mask_payload(source, mask)
    saved = payload.to_dict()
    assert "crop_region" not in saved and "crop_padding_px" not in saved
    assert MaskPayload.from_dict(saved) == payload


def test_reusable_document_keeps_exact_source_and_rejects_unknown_fields():
    source, _, mask = fixtures()
    payload = create_mask_payload(source, mask, feather_px=2,
                                  crop_context=True, crop_padding_px=1)
    raw = export_mask_document(payload, source)
    assert import_mask_document(raw, source) == payload
    altered = png(Image.new("RGB", (9, 9), (99, 20, 31)))
    with pytest.raises(ValueError, match="source image no longer matches"):
        import_mask_document(raw, altered)
    document = json.loads(raw)
    document["payload"]["unreviewed_extension"] = True
    with pytest.raises(ValueError, match="unsupported fields"):
        import_mask_document(json.dumps(document).encode(), source)
    document = json.loads(raw)
    document["version"] = 2
    with pytest.raises(ValueError, match="unsupported"):
        import_mask_document(json.dumps(document).encode(), source)
