"""Original-preserving resize versions shared by AI-02 and future EDIT-01 tools.

Each version is a complete image family in its own atomically published folder.
An immutable receipt binds all family bytes; interrupted staging is never inventory.
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass
import base64
from datetime import datetime, timezone
import hashlib
import io
import json
import os
from pathlib import Path
import shutil
from uuid import uuid4

from PIL import Image, ImageOps, PngImagePlugin, __version__ as PILLOW_VERSION

from .external_write_transaction import atomic_verified_bytes
from .training_source_io import _assert_unredirected, read_stable_training_source
from .verified_transfer import VerifiedTransferEngine

ADAPTER_ID = "collectigen.pillow.lanczos.v1"
ROTATION_ADAPTER_ID = "collectigen.pillow.rotate.v1"
MIRROR_ADAPTER_ID = "collectigen.pillow.mirror.v1"
CROP_ADAPTER_ID = "collectigen.pillow.centersquarecrop.v1"
LANDSCAPE_4_3_CROP_ADAPTER_ID = "collectigen.pillow.center4x3crop.v1"
PNG_CONVERSION_ADAPTER_ID = "collectigen.pillow.pngcopy.v1"
SUPPORTED_CONVERSION_FORMATS = ("JPEG", "WEBP")
CROP_ASPECT_LANDSCAPE_4_3 = "4:3"
CLOCKWISE_QUARTER_TURNS = 1
COUNTERCLOCKWISE_QUARTER_TURNS = 1
ROTATION_CLOCKWISE = "clockwise"
ROTATION_COUNTERCLOCKWISE = "counterclockwise"
ROTATION_DIRECTIONS = (ROTATION_CLOCKWISE, ROTATION_COUNTERCLOCKWISE)
MIRROR_AXIS = "horizontal"
MIRROR_VERTICAL_AXIS = "vertical"
MIRROR_AXES = (MIRROR_AXIS, MIRROR_VERTICAL_AXIS)
CROP_ANCHOR = "center"
MAX_SOURCE_BYTES = 256 * 1024 * 1024
MAX_PIXELS = 40_000_000


def _encoded(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False) + "\n").encode("utf-8")


def _digest(value):
    return hashlib.sha256(_encoded(value)).hexdigest()


def _result_name(fingerprint, operation="resize"):
    stem = {"rotate": "rotated-", "flip": "flipped-", "crop": "cropped-",
            "convert": "converted-"}.get(operation, "resized-")
    return stem + fingerprint + ".png"


def _centered_square_box(size):
    """The one retained square: side = shorter edge, anchored at center.

    Odd side differences split with the extra pixel going to the right/bottom,
    because the left/top offset is floored. The exact box is stored in the
    recipe, so the preview, the receipt and the write cannot disagree.
    """
    width, height = int(size[0]), int(size[1])
    side = min(width, height)
    left = (width - side) // 2
    top = (height - side) // 2
    return (left, top, left + side, top + side)


def _centered_landscape_4_3_box(size):
    """The largest exact 4:3 landscape box, anchored at the center.

    The box is 4k × 3k pixels for the largest integer k that fits, so the
    retained rectangle is exactly 4:3 rather than rounded. Residual margins
    split with the extra pixel going to the right/bottom, because the left/top
    offset is floored. The exact box is stored in the recipe, so the preview,
    the receipt and the write cannot disagree.
    """
    width, height = int(size[0]), int(size[1])
    scale = min(width // 4, height // 3)
    if scale < 1:
        raise ValueError("This image is too small for a centered 4:3 crop.")
    left = (width - 4 * scale) // 2
    top = (height - 3 * scale) // 2
    return (left, top, left + 4 * scale, top + 3 * scale)


def _crop_margins(size, box):
    width, height = int(size[0]), int(size[1])
    left, top, right, bottom = box
    return {"left": left, "top": top, "right": width - right, "bottom": height - bottom}


def _read(path):
    _assert_unredirected(path)
    if path.stat().st_size > MAX_SOURCE_BYTES:
        raise ValueError("This file exceeds the bounded resize input limit (256 MiB).")
    return read_stable_training_source(path)


PROTECTED_FAMILY_SUFFIXES = (".tags.json", ".txt", ".xmp")


def protected_family_paths(source):
    """Return one image and its owned sidecars, the exact protected family."""
    source = Path(source)
    paths = [source]
    for suffix in PROTECTED_FAMILY_SUFFIXES:
        path = source.with_suffix(suffix)
        if path.exists():
            paths.append(path)
    return tuple(paths)


def _family(source):
    result = {}
    owned = set(protected_family_paths(source))
    for suffix in (source.suffix, *PROTECTED_FAMILY_SUFFIXES):
        path = source if suffix == source.suffix else source.with_suffix(suffix)
        if path not in owned:
            continue
        raw, identity = _read(path)
        result[suffix] = {"raw": raw, "identity": identity}
    return result


def _identities(family):
    return {key: value["identity"] for key, value in family.items()}


def _decode(raw):
    image = Image.open(io.BytesIO(raw))
    if image.width * image.height > MAX_PIXELS:
        raise ValueError("The manual adapter supports up to 40 megapixels per image.")
    if getattr(image, "n_frames", 1) != 1:
        raise ValueError("Animated and multi-frame sources require a separate adapter.")
    if image.format not in {"PNG", "JPEG", "WEBP"} or image.mode not in {"RGB", "RGBA", "L", "LA"}:
        raise ValueError("This adapter supports single-frame PNG, JPEG and WebP in RGB, RGBA, L or LA mode.")
    image.load()
    return image


def preview_resize(source, target_size, policy, *, force=False, allow_derivative=False, model_spec=None):
    """Freeze source/family bytes and a portable ordered recipe; no writes."""
    source = Path(source).absolute()
    family = _family(source)
    if source.suffix not in family:
        raise ValueError("Source image is unavailable.")
    raw = family[source.suffix]["raw"]
    image = _decode(raw)
    annotation_raw = family.get(".tags.json", {}).get("raw")
    annotation = json.loads(annotation_raw) if annotation_raw else {}
    if (image.info.get("collectigen_derivative") or annotation.get("derivative_lineage")) and not allow_derivative:
        raise ValueError("This is already a derivative. Explicitly allow a new reviewed version to resize it again.")
    size = tuple(target_size)
    if len(size) != 2 or any(type(v) is not int or v <= 0 for v in size) or size[0] * size[1] > MAX_PIXELS:
        raise ValueError("Choose positive output dimensions up to 40 megapixels.")
    display = ImageOps.exif_transpose(image)
    # Integer rounding may change either dimension by at most one pixel.
    if abs(size[0] * display.height - size[1] * display.width) > max(display.size):
        raise ValueError("Resize must preserve the source aspect ratio.")
    if size == display.size:
        raise ValueError("The target has the same dimensions as the current image.")
    # External XMP may assert stale dimensions and crop regions. Retain exact
    # source evidence in the recovery version; do not publish it as current.
    receipt = {
        "schema_version": 1, "source": str(source), "source_family": _identities(family),
        "source_size": list(display.size), "target_size": list(size),
        "source_format": image.format, "source_mode": image.mode,
        "recipe": {"operation": "resize", "adapter": ADAPTER_ID,
                   "revision": PILLOW_VERSION, "model": None, "resampling": "LANCZOS",
                   "target_size": list(size), "policy": deepcopy(policy), "output_format": "PNG",
                   "review_policy": "new-image-unreviewed-v1"},
        "scale": size[0] / display.width, "allow_derivative": bool(allow_derivative),
        "force_token": uuid4().hex if force else "",
        "effects": "Lossless PNG output; aspect ratio retained within pixel rounding. "
                   "Resampling can soften detail or introduce ringing; upscaling does not recover true detail. "
                   "Alpha and ICC are retained; orientation is applied. Exact original bytes and sidecars remain protected. "
                   "Confirmed Image Knowledge and TXT are linked to the new version; projection checks become stale. "
                   "External XMP remains source evidence in the retained original family.",
        "gpu": "Not used (local CPU)", "time": "Not benchmarked; depends on source and target pixels.",
        "estimated_bytes": sum(len(v["raw"]) for v in family.values()) + size[0] * size[1] * 8 + 65536,
    }
    if model_spec is not None:
        if not model_spec.get("runtime", {}).get("ready"):
            raise ValueError(model_spec.get("runtime", {}).get("error") or "The native AI runtime is unavailable; review Setup.")
        if display.width * display.height * 16 > MAX_PIXELS:
            raise ValueError("This AI adapter supports source images up to 2.5 MP (40 MP native 4x intermediate).")
        if size[0] <= display.width or size[1] <= display.height:
            raise ValueError("The AI upscale adapter is only for increasing resolution.")
        if image.mode not in {"RGB", "RGBA"}:
            raise ValueError("The AI adapter supports RGB and RGBA sources only.")
        from .resolution_ai import ADAPTER_ID as AI_ADAPTER_ID
        receipt["model_spec"] = deepcopy(model_spec)
        receipt["recipe"].update(adapter=AI_ADAPTER_ID, revision=model_spec["revision"],
            model={k: deepcopy(v) for k, v in model_spec.items() if k != "path"}, resampling="RRDB 4x then Lanczos to exact target")
        receipt["gpu"] = f"Local AI execution: {model_spec['device']}"
        receipt["effects"] += " AI may invent or alter detail; review output content and quality before using it. Tiled boundaries can differ from whole-image inference."
        receipt["estimated_bytes"] += display.width * display.height * 16 * 4
    receipt["fingerprint"] = _digest(receipt)
    return receipt


def preview_rotation(source, policy, *, force=False, allow_derivative=False):
    """Freeze source/family bytes and one clockwise quarter turn; no writes."""
    return _preview_rotation(source, policy, ROTATION_CLOCKWISE,
                              force=force, allow_derivative=allow_derivative)


def preview_counterclockwise_rotation(source, policy, *, force=False, allow_derivative=False):
    """Freeze source/family bytes and one counterclockwise quarter turn; no writes."""
    return _preview_rotation(source, policy, ROTATION_COUNTERCLOCKWISE,
                              force=force, allow_derivative=allow_derivative)


def _preview_rotation(source, policy, direction, *, force=False, allow_derivative=False):
    """Freeze source/family bytes and one quarter turn in the named direction.

    One manual action: the whole image turns 90 degrees clockwise or
    counterclockwise, so width and height swap exactly. No resampling happens
    and no model is involved. The direction is stored in the recipe and receipt
    so the two turns keep distinct identities and destinations. The source
    orientation is applied once and the new file is written upright, so it
    never claims a second rotation.
    """
    if direction not in ROTATION_DIRECTIONS:
        raise ValueError("The rotation direction must be clockwise or counterclockwise.")
    source = Path(source).absolute()
    family = _family(source)
    if source.suffix not in family:
        raise ValueError("Source image is unavailable.")
    raw = family[source.suffix]["raw"]
    image = _decode(raw)
    annotation_raw = family.get(".tags.json", {}).get("raw")
    annotation = json.loads(annotation_raw) if annotation_raw else {}
    if (image.info.get("collectigen_derivative") or annotation.get("derivative_lineage")) and not allow_derivative:
        raise ValueError("This is already a derivative. Explicitly allow a new reviewed version to rotate it again.")
    display = ImageOps.exif_transpose(image)
    size = (display.height, display.width)
    if min(display.size) <= 0 or max(size) > MAX_PIXELS:
        raise ValueError("The manual adapter supports up to 40 megapixels per image.")
    recipe = {"operation": "rotate", "adapter": ROTATION_ADAPTER_ID,
              "revision": PILLOW_VERSION, "model": None,
              "quarter_turns": (CLOCKWISE_QUARTER_TURNS if direction == ROTATION_CLOCKWISE
                                else COUNTERCLOCKWISE_QUARTER_TURNS), "direction": direction,
              "target_size": list(size), "policy": deepcopy(policy), "output_format": "PNG",
              "review_policy": "new-image-unreviewed-v1"}
    receipt = {
        "schema_version": 1, "source": str(source), "source_family": _identities(family),
        "source_size": list(display.size), "target_size": list(size),
        "source_format": image.format, "source_mode": image.mode,
        "recipe": recipe,
        "scale": 1.0, "allow_derivative": bool(allow_derivative),
        "force_token": uuid4().hex if force else "",
        "effects": f"Lossless PNG output; every pixel turns 90 degrees {direction} and the axes swap. "
                   "No resampling or model is used. Alpha and ICC are retained; the source orientation is "
                   "applied once and the new file is stored upright, so it does not assert a second rotation. "
                   "EXIF pixel dimensions are updated to the turned size. Exact original bytes and sidecars "
                   "remain protected. Confirmed Image Knowledge and TXT are linked to the new version; "
                   "projection checks become stale. External XMP stays source evidence in the retained family.",
        "gpu": "Not used (local CPU)",
        "time": "One bounded decode and one quarter-turn transpose; not benchmarked.",
        "estimated_bytes": sum(len(v["raw"]) for v in family.values()) + display.width * display.height * 8 + 65536,
    }
    receipt["fingerprint"] = _digest(receipt)
    return receipt


def _preview_mirror(source, policy, axis, *, force=False, allow_derivative=False):
    """Freeze source/family bytes and one mirror across the given axis; no writes.

    One manual action: every pixel is reflected across the named axis. A
    horizontal mirror reverses columns left-to-right; a vertical mirror
    reverses rows top-to-bottom. Either way width and height are unchanged,
    no resampling happens, and the axis is stored in the recipe and receipt so
    the two mirrors keep distinct identities. Neither is the clockwise quarter
    turn.
    """
    if axis not in MIRROR_AXES:
        raise ValueError("The mirror axis must be horizontal or vertical.")
    source = Path(source).absolute()
    family = _family(source)
    if source.suffix not in family:
        raise ValueError("Source image is unavailable.")
    raw = family[source.suffix]["raw"]
    image = _decode(raw)
    annotation_raw = family.get(".tags.json", {}).get("raw")
    annotation = json.loads(annotation_raw) if annotation_raw else {}
    if (image.info.get("collectigen_derivative") or annotation.get("derivative_lineage")) and not allow_derivative:
        raise ValueError(f"This is already a derivative. Explicitly allow a new reviewed version to {axis}ly flip it again.")
    display = ImageOps.exif_transpose(image)
    size = display.size
    if min(size) <= 0 or size[0] * size[1] > MAX_PIXELS:
        raise ValueError("The manual adapter supports up to 40 megapixels per image.")
    recipe = {"operation": "flip", "adapter": MIRROR_ADAPTER_ID,
              "revision": PILLOW_VERSION, "model": None,
              "axis": axis, "target_size": list(size),
              "policy": deepcopy(policy), "output_format": "PNG",
              "review_policy": "new-image-unreviewed-v1"}
    if axis == MIRROR_AXIS:
        pixel_change = "every column reverses left to right"
        axis_note = "This is a horizontal mirror, not a quarter turn: widths and heights do not swap."
    else:
        pixel_change = "every row reverses top to bottom"
        axis_note = "This is a vertical mirror, not a quarter turn: widths and heights do not swap."
    receipt = {
        "schema_version": 1, "source": str(source), "source_family": _identities(family),
        "source_size": list(size), "target_size": list(size),
        "source_format": image.format, "source_mode": image.mode,
        "recipe": recipe,
        "scale": 1.0, "allow_derivative": bool(allow_derivative),
        "force_token": uuid4().hex if force else "",
        "effects": f"Lossless PNG output; {pixel_change} and the dimensions stay "
                   "exactly the same. No resampling or model is used. Alpha and ICC are retained; the "
                   "source orientation is applied once and the new file is stored upright, so it does "
                   f"not assert a second rotation. {axis_note} EXIF pixel dimensions keep the same size. Exact "
                   "original bytes and sidecars remain protected. Confirmed Image Knowledge and TXT "
                   "are linked to the new version; projection checks become stale. External XMP stays "
                   "source evidence in the retained family.",
        "gpu": "Not used (local CPU)",
        "time": f"One bounded decode and one {axis} flip; not benchmarked.",
        "estimated_bytes": sum(len(v["raw"]) for v in family.values()) + size[0] * size[1] * 8 + 65536,
    }
    receipt["fingerprint"] = _digest(receipt)
    return receipt


def preview_horizontal_flip(source, policy, *, force=False, allow_derivative=False):
    """Freeze one left-to-right mirror plan; dimensions stay put."""
    return _preview_mirror(source, policy, MIRROR_AXIS, force=force, allow_derivative=allow_derivative)


def preview_vertical_flip(source, policy, *, force=False, allow_derivative=False):
    """Freeze one top-to-bottom mirror plan; dimensions stay put."""
    return _preview_mirror(source, policy, MIRROR_VERTICAL_AXIS, force=force, allow_derivative=allow_derivative)


def preview_centered_square_crop(source, policy, *, force=False, allow_derivative=False):
    """Freeze source/family bytes and one centered square crop; no writes.

    One manual action: the retained area is the largest square that fits,
    anchored at the center, so the shorter edge is kept whole and the longer
    edge loses its margins. No resampling happens and no model is involved.
    An odd margin difference keeps the extra pixel on the right/bottom.
    """
    source = Path(source).absolute()
    family = _family(source)
    if source.suffix not in family:
        raise ValueError("Source image is unavailable.")
    raw = family[source.suffix]["raw"]
    image = _decode(raw)
    annotation_raw = family.get(".tags.json", {}).get("raw")
    annotation = json.loads(annotation_raw) if annotation_raw else {}
    if (image.info.get("collectigen_derivative") or annotation.get("derivative_lineage")) and not allow_derivative:
        raise ValueError("This is already a derivative. Explicitly allow a new reviewed version to crop it again.")
    display = ImageOps.exif_transpose(image)
    size = display.size
    if min(size) <= 0 or size[0] * size[1] > MAX_PIXELS:
        raise ValueError("The manual adapter supports up to 40 megapixels per image.")
    if size[0] == size[1]:
        raise ValueError("This image is already square; a centered square crop would keep every pixel and change nothing.")
    box = _centered_square_box(size)
    side = box[2] - box[0]
    margins = _crop_margins(size, box)
    recipe = {"operation": "crop", "adapter": CROP_ADAPTER_ID,
              "revision": PILLOW_VERSION, "model": None,
              "anchor": CROP_ANCHOR, "box": list(box),
              "retained_size": [side, side], "discarded_margins": margins,
              "target_size": [side, side],
              "policy": deepcopy(policy), "output_format": "PNG",
              "review_policy": "new-image-unreviewed-v1"}
    receipt = {
        "schema_version": 1, "source": str(source), "source_family": _identities(family),
        "source_size": list(size), "target_size": [side, side],
        "source_format": image.format, "source_mode": image.mode,
        "recipe": recipe,
        "scale": 1.0, "allow_derivative": bool(allow_derivative),
        "force_token": uuid4().hex if force else "",
        "effects": f"Lossless PNG output; the retained area is the centered {side} × {side} square "
                   f"x {box[0]}..{box[2]}, y {box[1]}..{box[3]} of the {size[0]} × {size[1]} source. "
                   f"Pixel columns/rows outside it are discarded from this version only: "
                   f"{margins['left']} px left, {margins['right']} px right, {margins['top']} px top, "
                   f"{margins['bottom']} px bottom. No resampling or model is used, so every retained "
                   "pixel is unchanged. Alpha and ICC are retained; the source orientation is applied "
                   "once and the new file is stored upright. EXIF pixel dimensions are updated to the "
                   "square size. Exact original bytes and sidecars remain protected and can be "
                   "recovered; the original is never rewritten. Confirmed Image Knowledge and TXT are "
                   "linked to the new version; projection checks become stale. External XMP stays "
                   "source evidence in the retained family.",
        "gpu": "Not used (local CPU)",
        "time": "One bounded decode and one crop; not benchmarked.",
        "estimated_bytes": sum(len(v["raw"]) for v in family.values()) + side * side * 8 + 65536,
    }
    receipt["fingerprint"] = _digest(receipt)
    return receipt


def preview_centered_landscape_4_3_crop(source, policy, *, force=False, allow_derivative=False):
    """Freeze source/family bytes and one centered landscape 4:3 crop; no writes.

    One manual action: the retained area is the largest exact 4:3 landscape
    rectangle that fits, anchored at the center, so the shorter ratio is kept
    whole and the longer one loses its margins. No resampling happens and no
    model is involved. An odd margin difference keeps the extra pixel on the
    right/bottom. A source that is already exactly 4:3 would keep every pixel,
    and a source smaller than 4 × 3 pixels cannot hold the box; both refuse
    instead of publishing a no-op version.
    """
    source = Path(source).absolute()
    family = _family(source)
    if source.suffix not in family:
        raise ValueError("Source image is unavailable.")
    raw = family[source.suffix]["raw"]
    image = _decode(raw)
    annotation_raw = family.get(".tags.json", {}).get("raw")
    annotation = json.loads(annotation_raw) if annotation_raw else {}
    if (image.info.get("collectigen_derivative") or annotation.get("derivative_lineage")) and not allow_derivative:
        raise ValueError("This is already a derivative. Explicitly allow a new reviewed version to crop it again.")
    display = ImageOps.exif_transpose(image)
    size = display.size
    if min(size) <= 0 or size[0] * size[1] > MAX_PIXELS:
        raise ValueError("The manual adapter supports up to 40 megapixels per image.")
    box = _centered_landscape_4_3_box(size)
    retained_width, retained_height = box[2] - box[0], box[3] - box[1]
    if box == (0, 0, size[0], size[1]):
        raise ValueError("This image is already 4:3; a centered 4:3 crop would keep every pixel and change nothing.")
    margins = _crop_margins(size, box)
    recipe = {"operation": "crop", "adapter": LANDSCAPE_4_3_CROP_ADAPTER_ID,
              "revision": PILLOW_VERSION, "model": None,
              "anchor": CROP_ANCHOR, "aspect": CROP_ASPECT_LANDSCAPE_4_3,
              "box": list(box),
              "retained_size": [retained_width, retained_height], "discarded_margins": margins,
              "target_size": [retained_width, retained_height],
              "policy": deepcopy(policy), "output_format": "PNG",
              "review_policy": "new-image-unreviewed-v1"}
    receipt = {
        "schema_version": 1, "source": str(source), "source_family": _identities(family),
        "source_size": list(size), "target_size": [retained_width, retained_height],
        "source_format": image.format, "source_mode": image.mode,
        "recipe": recipe,
        "scale": 1.0, "allow_derivative": bool(allow_derivative),
        "force_token": uuid4().hex if force else "",
        "effects": f"Lossless PNG output; the retained area is the centered landscape 4:3 "
                   f"({retained_width} × {retained_height}) rectangle x {box[0]}..{box[2]}, "
                   f"y {box[1]}..{box[3]} of the {size[0]} × {size[1]} source. No resampling or "
                   "model is used, so every retained pixel is unchanged. Pixel columns/rows outside "
                   f"it are discarded from this version only: {margins['left']} px left, "
                   f"{margins['right']} px right, {margins['top']} px top, {margins['bottom']} px bottom. "
                   "Alpha and ICC are retained; the source orientation is applied once and the new "
                   "file is stored upright. EXIF pixel dimensions are updated to the cropped size. "
                   "Exact original bytes and sidecars remain protected and can be recovered; the "
                   "original is never rewritten. Confirmed Image Knowledge and TXT are linked to the "
                   "new version; projection checks become stale. External XMP stays source evidence "
                   "in the retained family.",
        "gpu": "Not used (local CPU)",
        "time": "One bounded decode and one crop; not benchmarked.",
        "estimated_bytes": sum(len(v["raw"]) for v in family.values()) + retained_width * retained_height * 8 + 65536,
    }
    receipt["fingerprint"] = _digest(receipt)
    return receipt


def preview_png_conversion(source, policy, *, force=False, allow_derivative=False):
    """Freeze source/family bytes and one lossless PNG copy; no writes.

    One manual action: the exact decoded pixels are re-encoded as PNG at the
    same dimensions, with no resampling, crop, rotation or model. A source that
    is already PNG would only duplicate itself, so it refuses instead of
    publishing a no-op version. Formats and pixel modes the derivative decoder
    cannot read unambiguously (animated or multi-frame files, palette, CMYK and
    other exotic modes) are refused for the same reason.
    """
    source = Path(source).absolute()
    family = _family(source)
    if source.suffix not in family:
        raise ValueError("Source image is unavailable.")
    raw = family[source.suffix]["raw"]
    image = _decode(raw)
    annotation_raw = family.get(".tags.json", {}).get("raw")
    annotation = json.loads(annotation_raw) if annotation_raw else {}
    if (image.info.get("collectigen_derivative") or annotation.get("derivative_lineage")) and not allow_derivative:
        raise ValueError("This is already a derivative. Explicitly allow a new reviewed version to convert it again.")
    if image.format not in SUPPORTED_CONVERSION_FORMATS:
        raise ValueError("This image is already PNG; a PNG copy would duplicate it instead of converting a format.")
    display = ImageOps.exif_transpose(image)
    size = display.size
    if min(size) <= 0 or size[0] * size[1] > MAX_PIXELS:
        raise ValueError("The manual adapter supports up to 40 megapixels per image.")
    if display.mode != image.mode or display.mode not in {"RGB", "RGBA", "L", "LA"}:
        raise ValueError(
            "The PNG copy needs one unambiguous RGB, RGBA, grayscale or grayscale-alpha picture; "
            "palette, CMYK and other converted modes are refused."
        )
    recipe = {"operation": "convert", "adapter": PNG_CONVERSION_ADAPTER_ID,
              "revision": PILLOW_VERSION, "model": None,
              "source_format": image.format, "source_mode": image.mode,
              "target_size": list(size),
              "policy": deepcopy(policy), "output_format": "PNG",
              "review_policy": "new-image-unreviewed-v1"}
    receipt = {
        "schema_version": 1, "source": str(source), "source_family": _identities(family),
        "source_size": list(size), "target_size": list(size),
        "source_format": image.format, "source_mode": image.mode,
        "recipe": recipe,
        "scale": 1.0, "allow_derivative": bool(allow_derivative),
        "force_token": uuid4().hex if force else "",
        "effects": f"Lossless PNG output; every decoded pixel of the {image.format} source is re-encoded "
                   "unchanged at the same dimensions. No resampling, crop, rotation or model is used, so this "
                   "conversion cannot add detail and does not undo compression the source already carries. "
                   "Alpha and ICC are retained; the source orientation is applied once and the new file is "
                   "stored upright. Exact original bytes and sidecars remain protected and the original is "
                   "never rewritten. Confirmed Image Knowledge and TXT are linked to the new version; "
                   "projection checks become stale. External XMP stays source evidence in the retained family.",
        "gpu": "Not used (local CPU)",
        "time": "One bounded decode and one lossless PNG encode; not benchmarked.",
        "estimated_bytes": sum(len(v["raw"]) for v in family.values()) + size[0] * size[1] * 8 + 65536,
    }
    receipt["fingerprint"] = _digest(receipt)
    return receipt


class DerivativeStore:
    """Contained immutable versions, exact read-back and reversible visibility."""

    def __init__(self, root):
        self.root = Path(root).absolute()

    def _validate_root(self):
        _assert_unredirected(self.root)
        self.root.mkdir(parents=True, exist_ok=True)
        _assert_unredirected(self.root)

    @staticmethod
    def _key(fingerprint):
        if not isinstance(fingerprint, str) or len(fingerprint) != 64 or any(c not in "0123456789abcdef" for c in fingerprint):
            raise ValueError("Invalid derivative identity.")
        return fingerprint

    def _version(self, fingerprint):
        return self.root / self._key(fingerprint)

    def destination(self, plan):
        operation = plan.get("recipe", {}).get("operation", "resize")
        return self._version(plan["fingerprint"]) / _result_name(plan["fingerprint"], operation)

    def _verify(self, folder, *, expected=None):
        _assert_unredirected(folder)
        raw, _ = _read(folder / "receipt.json")
        receipt = json.loads(raw)
        if receipt.get("schema_version") != 1 or receipt.get("fingerprint") != folder.name.removesuffix(".undone"):
            raise ValueError("Derivative receipt identity is invalid.")
        if expected is not None and receipt["fingerprint"] != expected:
            raise ValueError("The derivative differs from the reviewed result.")
        plan = receipt.get("plan", {})
        if _digest({k: v for k, v in plan.items() if k != "fingerprint"}) != receipt["fingerprint"]:
            raise ValueError("Retained resize plan fingerprint is invalid.")
        result_name = receipt.get("result_name", "result.png")
        allowed_names = {"result.png", _result_name(receipt["fingerprint"])}
        if plan.get("recipe", {}).get("operation") == "rotate":
            allowed_names.add(_result_name(receipt["fingerprint"], "rotate"))
        if plan.get("recipe", {}).get("operation") == "flip":
            allowed_names.add(_result_name(receipt["fingerprint"], "flip"))
        if plan.get("recipe", {}).get("operation") == "crop":
            allowed_names.add(_result_name(receipt["fingerprint"], "crop"))
        if plan.get("recipe", {}).get("operation") == "convert":
            allowed_names.add(_result_name(receipt["fingerprint"], "convert"))
        if result_name not in allowed_names:
            raise ValueError("Invalid derivative result name.")
        result_stem = Path(result_name).stem
        expected_names = {result_name}
        for suffix, identity in plan["source_family"].items():
            expected_names.add("original" + suffix.lower())
            if suffix in {".tags.json", ".txt"}:
                expected_names.add(result_stem + suffix)
            if receipt["files"].get("original" + suffix.lower()) != identity["sha256"]:
                raise ValueError("Protected source family is incomplete or differs from the reviewed source.")
        if set(receipt["files"]) != expected_names:
            raise ValueError("Derivative receipt has missing or unsafe family members.")
        if {p.name for p in folder.iterdir()} != expected_names | {"receipt.json"}:
            raise ValueError("Retained version contains missing or unexpected files; recovery requires review.")
        for name, sha in receipt["files"].items():
            if name not in {result_name, result_stem + ".tags.json", result_stem + ".txt", "original.png", "original.jpg", "original.jpeg", "original.webp", "original.tags.json", "original.txt", "original.xmp"}:
                raise ValueError("Derivative receipt contains an unsafe family member.")
            _, identity = _read(folder / name)
            if identity["sha256"] != sha:
                raise ValueError("A retained derivative or original changed; recovery requires review.")
        with Image.open(folder / result_name) as image:
            image.load()
            if list(image.size) != receipt["plan"]["target_size"]:
                raise ValueError("Derivative dimensions failed read-back.")
        return receipt

    def recover(self, fingerprint):
        """Read-only restart verification; never replay an uncertain mutation."""
        folder = self._version(fingerprint)
        if not folder.exists():
            return {"state": "unpublished", "fingerprint": fingerprint,
                    "message": "No published version. Original is unchanged; preview again to retry. Staged work is not inventory."}
        result = self._verify(folder, expected=fingerprint)
        return {**result, "state": "verified", "output": str(folder / result.get("result_name", "result.png")), "store_root": str(self.root)}


    def history(self, limit=100):
        """Bounded read-only recovery inventory of published versions only."""
        _assert_unredirected(self.root)
        if not self.root.is_dir():
            return []
        results = []
        for index, entry in enumerate(self.root.iterdir()):
            if index >= 1000 or len(results) >= limit:
                break
            if len(entry.name) != 64:
                continue
            try:
                results.append(self.recover(self._key(entry.name)))
            except (ValueError, OSError, RuntimeError) as exc:
                results.append({"state": "unavailable", "fingerprint": entry.name, "error": str(exc), "store_root": str(self.root)})
        return results

    def execute(self, plan, *, cancelled=lambda: False, guard=lambda: None):
        body = {k: v for k, v in plan.items() if k != "fingerprint"}
        if _digest(body) != plan.get("fingerprint"):
            raise ValueError("Resize preview changed; rebuild it before execution.")
        if "model_spec" in plan:
            from .resolution_ai import inspect_ai_model
            if inspect_ai_model(plan["model_spec"]["path"]) != plan["model_spec"]:
                raise ValueError("The AI model or runtime changed; preview again.")
        elif plan["recipe"].get("operation", "resize") == "rotate":
            if (plan["recipe"]["adapter"] != ROTATION_ADAPTER_ID
                    or plan["recipe"]["revision"] != PILLOW_VERSION
                    or plan["recipe"].get("quarter_turns") not in (CLOCKWISE_QUARTER_TURNS, COUNTERCLOCKWISE_QUARTER_TURNS)
                    or plan["recipe"].get("direction") not in ROTATION_DIRECTIONS):
                raise ValueError("The rotation adapter changed; preview again.")
        elif plan["recipe"].get("operation", "resize") == "flip":
            if (plan["recipe"]["adapter"] != MIRROR_ADAPTER_ID
                    or plan["recipe"]["revision"] != PILLOW_VERSION
                    or plan["recipe"].get("axis") not in MIRROR_AXES):
                raise ValueError("The mirror adapter changed; preview again.")
        elif plan["recipe"].get("operation", "resize") == "crop":
            if (plan["recipe"].get("adapter") not in (CROP_ADAPTER_ID, LANDSCAPE_4_3_CROP_ADAPTER_ID)
                    or plan["recipe"].get("revision") != PILLOW_VERSION
                    or plan["recipe"].get("anchor") != CROP_ANCHOR):
                raise ValueError("The centered crop adapter changed; preview again.")
        elif plan["recipe"].get("operation", "resize") == "convert":
            if (plan["recipe"].get("adapter") != PNG_CONVERSION_ADAPTER_ID
                    or plan["recipe"].get("revision") != PILLOW_VERSION
                    or plan["recipe"].get("output_format") != "PNG"
                    or plan["recipe"].get("source_format") not in SUPPORTED_CONVERSION_FORMATS):
                raise ValueError("The PNG conversion adapter changed; preview again.")
        elif plan["recipe"]["adapter"] != ADAPTER_ID or plan["recipe"]["revision"] != PILLOW_VERSION:
            raise ValueError("The resize adapter changed; preview again.")
        guard()
        source = Path(plan["source"])
        family = _family(source)
        if _identities(family) != plan["source_family"]:
            raise ValueError("Source image or sidecars changed after preview.")
        self._validate_root()
        destination = self._version(plan["fingerprint"])
        if destination.exists():
            return {**self.recover(plan["fingerprint"]), "reused": True}
        if cancelled():
            return {"state": "cancelled", "fingerprint": plan["fingerprint"]}
        if shutil.disk_usage(self.root).free < plan["estimated_bytes"]:
            raise ValueError("Insufficient space for the protected original and derivative.")
        stage = self.root / (".resize-" + uuid4().hex)
        stage.mkdir()
        try:
            image = _decode(family[source.suffix]["raw"])
            info = dict(image.info)
            transformed = ImageOps.exif_transpose(image)
            if plan["recipe"].get("operation", "resize") == "rotate":
                # One quarter turn; the recorded direction decides which way, and
                # the transpose never resamples. ROTATE_90 turns counterclockwise.
                if plan["recipe"].get("direction") == ROTATION_COUNTERCLOCKWISE:
                    output = transformed.transpose(Image.Transpose.ROTATE_90)
                else:
                    output = transformed.transpose(Image.Transpose.ROTATE_270)
                if list(output.size) != plan["target_size"]:
                    raise ValueError("The rotation dimensions changed; preview again.")
            elif plan["recipe"].get("operation", "resize") == "flip":
                # One mirror; the recorded axis decides which way the pixels reverse.
                if plan["recipe"].get("axis") == MIRROR_VERTICAL_AXIS:
                    output = transformed.transpose(Image.Transpose.FLIP_TOP_BOTTOM)
                else:
                    output = transformed.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
                if list(output.size) != plan["target_size"] or output.size != transformed.size:
                    raise ValueError("The mirrored dimensions changed; preview again.")
            elif plan["recipe"].get("operation", "resize") == "crop":
                # One centered crop; the exact retained box is in the recipe.
                box = tuple(int(v) for v in plan["recipe"]["box"])
                if plan["recipe"].get("adapter") == LANDSCAPE_4_3_CROP_ADAPTER_ID:
                    if box != _centered_landscape_4_3_box(transformed.size):
                        raise ValueError("The centered 4:3 crop area changed; preview again.")
                elif box != _centered_square_box(transformed.size):
                    raise ValueError("The centered square crop area changed; preview again.")
                output = transformed.crop(box)
                if list(output.size) != plan["target_size"]:
                    raise ValueError("The cropped dimensions changed; preview again.")
            elif plan["recipe"].get("operation", "resize") == "convert":
                # No geometry: the decoded pixels are re-encoded losslessly as PNG.
                if image.format != plan["source_format"] or image.mode != plan["source_mode"]:
                    raise ValueError("The source format or color mode changed; preview again.")
                output = transformed.copy()
                if list(output.size) != plan["target_size"] or output.mode != plan["source_mode"]:
                    raise ValueError("The converted image changed; preview again.")
            elif "model_spec" in plan:
                from .resolution_ai import resize_ai
                output = resize_ai(transformed, tuple(plan["target_size"]), plan["model_spec"], cancelled=cancelled)
            else:
                output = transformed.resize(tuple(plan["target_size"]), Image.Resampling.LANCZOS)
            lineage = {"schema_version": 1, "parent_sha256": plan["source_family"][source.suffix]["sha256"],
                       "fingerprint": plan["fingerprint"], "recipe": plan["recipe"],
                       "created_at": datetime.now(timezone.utc).isoformat()}
            if "model_spec" in plan:
                lineage["review_required"] = "AI-generated detail and technical quality require review."
            png = PngImagePlugin.PngInfo()
            binary_metadata = {}
            for key, value in info.items():
                if isinstance(value, str) and key != "collectigen_derivative":
                    png.add_itxt(key, value)
                elif isinstance(value, bytes) and key not in {"icc_profile", "exif"}:
                    binary_metadata[key] = {"encoding": "base64", "bytes": base64.b64encode(value).decode("ascii")}
            if binary_metadata:
                png.add_itxt("collectigen_source_metadata_bytes", json.dumps(binary_metadata, sort_keys=True))
            png.add_itxt("collectigen_derivative", json.dumps(lineage, ensure_ascii=False))
            options = {"pnginfo": png}
            if info.get("icc_profile"):
                options["icc_profile"] = info["icc_profile"]
            exif = transformed.getexif()
            if exif:
                exif[256], exif[257] = output.size
                exif[40962], exif[40963] = output.size
                exif[274] = 1
                options["exif"] = exif.tobytes()
            payload = io.BytesIO()
            output.save(payload, format="PNG", **options)
            result_name = _result_name(plan["fingerprint"], plan["recipe"].get("operation", "resize"))
            result_stem = Path(result_name).stem
            files = {result_name: payload.getvalue()}
            for suffix, member in family.items():
                files["original" + suffix.lower()] = member["raw"]
                if suffix == ".txt":
                    files[result_stem + ".txt"] = member["raw"]
                elif suffix == ".tags.json":
                    annotation = json.loads(member["raw"])
                    if not isinstance(annotation, dict) or annotation.get("schema_version", 1) > 6:
                        raise ValueError("Unsupported Image Knowledge; preserve source and update the application first.")
                    annotation = deepcopy(annotation)
                    annotation["image"] = result_name
                    annotation["derivative_lineage"] = lineage
                    annotation["file_identity"] = {}
                    annotation["projection_state"] = {}
                    annotation["standard_metadata"] = {}
                    annotation["review_status"] = "unreviewed"
                    files[result_stem + ".tags.json"] = _encoded(annotation)
            receipt = {"schema_version": 1, "fingerprint": plan["fingerprint"], "plan": plan,
                       "result_name": result_name,
                       "files": {name: hashlib.sha256(raw).hexdigest() for name, raw in files.items()}}
            for name, raw in files.items():
                if cancelled():
                    return {"state": "cancelled", "fingerprint": plan["fingerprint"]}
                atomic_verified_bytes(stage / name, raw, label="Resize version")
            atomic_verified_bytes(stage / "receipt.json", _encoded(receipt), label="Resize receipt")
            with Image.open(stage / result_name) as check:
                check.load()
                if check.size != output.size or check.mode != output.mode or check.tobytes() != output.tobytes():
                    raise ValueError("Resize pixel read-back failed.")
                if check.info.get("icc_profile") != info.get("icc_profile"):
                    raise ValueError("Resize color-profile read-back failed.")
                for key, value in info.items():
                    if isinstance(value, str) and key != "collectigen_derivative" and check.info.get(key) != value:
                        raise ValueError("Raw Metadata did not survive resizing.")
                if binary_metadata and json.loads(check.info.get("collectigen_source_metadata_bytes", "{}")) != binary_metadata:
                    raise ValueError("Binary source Metadata did not survive resizing.")
            guard()
            if _identities(_family(source)) != plan["source_family"]:
                raise ValueError("Source image or sidecars changed while resizing; result withheld.")
            if "model_spec" in plan:
                from .resolution_ai import inspect_ai_model
                if inspect_ai_model(plan["model_spec"]["path"]) != plan["model_spec"]:
                    raise ValueError("The AI model changed before publication; result withheld.")
            if cancelled():
                return {"state": "cancelled", "fingerprint": plan["fingerprint"]}
            _assert_unredirected(self.root)
            VerifiedTransferEngine._rename_no_replace(stage, destination)
            return {**self.recover(plan["fingerprint"]), "reused": False}
        finally:
            # This exact private staging directory was created by this call.
            # Published and externally redirected paths are never removed.
            if stage.exists():
                _assert_unredirected(stage)
                shutil.rmtree(stage)

    def undo(self, fingerprint):
        """Hide a verified version reversibly; imported copies use normal Ingest Undo."""
        folder = self._version(fingerprint)
        self._verify(folder, expected=fingerprint)
        target = self.root / (fingerprint + ".undone")
        VerifiedTransferEngine._rename_no_replace(folder, target)
        return {"state": "undone", "fingerprint": fingerprint, "store_root": str(self.root)}

    def restore(self, fingerprint):
        folder = self.root / (self._key(fingerprint) + ".undone")
        self._verify(folder, expected=fingerprint)
        VerifiedTransferEngine._rename_no_replace(folder, self._version(fingerprint))
        return self.recover(fingerprint)


@dataclass(frozen=True)
class DerivativeIngestHandoff:
    """Pin one verified saved version across Ingest preview and retry."""

    store_root: Path
    fingerprint: str
    output: Path
    receipt_files: tuple[tuple[str, str], ...]
    receipt_sha256: str

    @classmethod
    def from_verified_result(cls, result):
        if result.get("state") != "verified":
            raise ValueError("Choose a verified saved version before opening Ingest.")
        store = DerivativeStore(result["store_root"])
        fingerprint = store._key(result["fingerprint"])
        result_name = result.get("result_name", "result.png")
        expected = store._version(fingerprint) / result_name
        if Path(result["output"]).absolute() != expected:
            raise ValueError("Saved version output differs from its reviewed receipt.")
        files = result.get("files")
        if not isinstance(files, dict) or not files:
            raise ValueError("Saved version has no reviewed file-family hashes.")
        _, receipt_identity = _read(expected.parent / "receipt.json")
        return cls(store.root, fingerprint, expected, tuple(sorted(files.items())),
                   receipt_identity["sha256"])

    def check_review_status(self):
        """Cheap UI preflight; full receipt and hashes are rechecked in Ingest."""
        sidecar = self.output.with_suffix(".tags.json")
        if dict(self.receipt_files).get(sidecar.name) is not None:
            raw, _ = _read(sidecar)
            if json.loads(raw).get("review_status") != "unreviewed":
                raise ValueError(
                    "This saved version has an earlier review status and cannot return as a new "
                    "unreviewed result. Its protected files are unchanged. Create a new "
                    "reviewed version from the original."
                )

    def verify(self):
        """Recheck the same receipt and every export member; never adopt new bytes."""
        try:
            current = DerivativeStore(self.store_root).recover(self.fingerprint)
        except (ValueError, OSError, RuntimeError) as exc:
            raise ValueError(
                "This saved result changed after verification. Nothing was imported. "
                "Reload Saved Versions to inspect it."
            ) from exc
        if (Path(current["output"]) != self.output or
                tuple(sorted(current["files"].items())) != self.receipt_files):
            raise ValueError(
                "This saved result changed after verification. Nothing was imported. "
                "Reload Saved Versions to inspect it."
            )
        _, receipt_identity = _read(self.output.parent / "receipt.json")
        if receipt_identity["sha256"] != self.receipt_sha256:
            raise ValueError(
                "This saved result changed after verification. Nothing was imported. "
                "Reload Saved Versions to inspect it."
            )
        self.check_review_status()
        exported = {self.output.name, self.output.with_suffix(".tags.json").name,
                    self.output.with_suffix(".txt").name}
        return tuple((str(self.output.parent / name), digest)
                     for name, digest in self.receipt_files if name in exported)
