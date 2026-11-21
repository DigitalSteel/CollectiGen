from __future__ import annotations

import math
import os
from pathlib import Path
from unittest.mock import patch
from unittest.mock import MagicMock

import pytest
from PIL import Image

from core.resolution_policy import (
    DimensionCache,
    ResolutionInspector,
    ResolutionPolicy,
    ResolutionRecord,
    ResolutionState,
    ResizeReadiness,
    calculate_target_dimensions,
    filter_records,
)


@pytest.mark.parametrize(
    "values",
    [
        {"lower_mp": 0},
        {"upscale_target_mp": math.inf},
        {"upper_mp": math.nan},
        {"downscale_target_mp": -1},
        {"upscale_target_mp": 2},
        {"downscale_target_mp": 10},
        {"lower_mp": 9, "upper_mp": 9},
        {"upscale_target_mp": 10},
        {"downscale_target_mp": 2},
    ],
)
def test_policy_rejects_invalid_enabled_ranges_and_targets(values):
    with pytest.raises(ValueError):
        ResolutionPolicy(**values)


def test_disabled_directions_do_not_classify_or_validate_unused_values():
    policy = ResolutionPolicy(
        lower_enabled=False, lower_mp=math.nan, upscale_target_mp=-1,
        upper_enabled=False, upper_mp=math.nan, downscale_target_mp=-1,
    )
    assert policy.classify(1, 1) is ResolutionState.WITHIN_PREFERRED
    assert policy.classify(10_000, 10_000) is ResolutionState.WITHIN_PREFERRED


@pytest.mark.parametrize("field,value", [("lower_enabled", 1), ("upper_enabled", "yes")])
def test_policy_direction_switches_are_strict_booleans(field, value):
    with pytest.raises(ValueError, match="explicit booleans"):
        ResolutionPolicy(**{field: value})


def test_threshold_equality_is_within_and_enabled_directions_are_independent():
    policy = ResolutionPolicy(lower_mp=3, upper_mp=9)
    assert policy.classify(1000, 3000) is ResolutionState.WITHIN_PREFERRED
    assert policy.classify(3000, 3000) is ResolutionState.WITHIN_PREFERRED
    assert policy.classify(999, 3000) is ResolutionState.BELOW_PREFERRED
    assert policy.classify(3001, 3000) is ResolutionState.ABOVE_PREFERRED
    lower_off = ResolutionPolicy(lower_enabled=False)
    upper_off = ResolutionPolicy(upper_enabled=False)
    assert lower_off.classify(1, 1) is ResolutionState.WITHIN_PREFERRED
    assert upper_off.classify(10_000, 10_000) is ResolutionState.WITHIN_PREFERRED


def test_target_dimensions_preserve_unusual_aspect_and_report_scale():
    target = calculate_target_dimensions(37, 4096, 4)
    expected_scale = math.sqrt(4_000_000 / (37 * 4096))
    assert target == ResolutionPolicy().target_for(37, 4096)
    assert target.width == round(37 * expected_scale)
    assert target.height == round(4096 * expected_scale)
    assert target.scale == pytest.approx(expected_scale)
    assert target.width / target.height == pytest.approx(37 / 4096, abs=0.0001)


@pytest.mark.parametrize("dimensions", [(True, 10), (1.0, 10), (10, math.inf), (0, 10)])
def test_dimensions_must_be_finite_positive_integers(dimensions):
    assert ResolutionPolicy().classify(*dimensions) is ResolutionState.DIMENSIONS_UNAVAILABLE
    with pytest.raises(ValueError, match="positive integers"):
        calculate_target_dimensions(*dimensions, 4)


def _save_image(path: Path, size=(30, 20), *, format="PNG", exif=None, **save_kwargs):
    image = Image.new("RGB", size, "red")
    image.save(path, format=format, exif=exif, **save_kwargs)


def test_decode_uses_display_orientation_and_reports_image_evidence(tmp_path):
    path = tmp_path / "portrait.jpg"
    exif = Image.Exif()
    exif[274] = 6
    _save_image(path, (30, 20), format="JPEG", exif=exif, icc_profile=b"profile")

    record = ResolutionInspector().inspect_one(path)

    assert (record.width, record.height) == (20, 30)
    assert record.exif_orientation == 6
    assert record.format == "JPEG"
    assert record.mode == "RGB"
    assert record.frames == 1
    assert record.has_icc_profile
    assert record.dimensions_available and record.resize_ready


def test_unreadable_and_multiframe_fail_closed_without_hiding_dimensions(tmp_path):
    broken = tmp_path / "broken.png"
    broken.write_bytes(b"not an image")
    animated = tmp_path / "animated.gif"
    frames = [Image.new("RGB", (8, 6), color) for color in ("red", "blue")]
    frames[0].save(animated, save_all=True, append_images=frames[1:], format="GIF")

    unreadable = ResolutionInspector().inspect_one(broken)
    multi = ResolutionInspector().inspect_one(animated)

    assert unreadable.state is ResolutionState.DIMENSIONS_UNAVAILABLE
    assert not unreadable.dimensions_available
    assert unreadable.resize_readiness is ResizeReadiness.DIMENSIONS_UNAVAILABLE
    assert unreadable.error
    assert (multi.width, multi.height, multi.frames) == (8, 6, 2)
    assert multi.dimensions_available
    assert multi.resize_readiness is ResizeReadiness.ANIMATED_OR_MULTIFRAME
    assert not multi.resize_ready


def test_static_unsupported_format_keeps_dimensions_available(tmp_path):
    path = tmp_path / "static.gif"
    _save_image(path, (11, 7), format="GIF")

    record = ResolutionInspector().inspect_one(path)

    assert (record.width, record.height, record.frames) == (11, 7, 1)
    assert record.dimensions_available
    assert record.resize_readiness is ResizeReadiness.UNSUPPORTED_FORMAT
    assert not record.resize_ready


def test_cache_hits_exact_identity_and_rereads_stale_source(tmp_path):
    path = tmp_path / "source.png"
    cache_path = tmp_path / "dimensions.sqlite3"
    _save_image(path, (20, 10))
    with DimensionCache(cache_path) as cache:
        inspector = ResolutionInspector(cache=cache)
        first = inspector.inspect_one(path)
        hit = inspector.inspect_one(path)
        _save_image(path, (40, 15))
        os.utime(path, ns=(first.identity.mtime_ns + 1_000_000_000,) * 2)
        stale = inspector.inspect_one(path)

    assert not first.cache_hit
    assert hit.cache_hit
    assert hit.identity == first.identity
    assert not stale.cache_hit
    assert (stale.width, stale.height) == (40, 15)
    assert stale.identity != first.identity


def test_cache_failure_degrades_to_decode(tmp_path):
    unusable = tmp_path / "directory"
    unusable.mkdir()
    cache = DimensionCache(unusable)
    path = tmp_path / "source.png"
    _save_image(path)
    assert not cache.available
    assert ResolutionInspector(cache=cache).inspect_one(path).dimensions_available


def test_malformed_cache_row_is_ignored_and_rebuilt(tmp_path):
    path = tmp_path / "source.png"
    _save_image(path, (20, 10))
    with DimensionCache(tmp_path / "cache.sqlite3") as cache:
        identity = cache_identity = ResolutionInspector(cache=cache).inspect_one(path).identity
        cache._connection.execute("UPDATE dimensions SET width=-5 WHERE path=?", (identity.path,))
        cache._connection.commit()
        record = ResolutionInspector(cache=cache).inspect_one(path)
    assert cache_identity == record.identity
    assert not record.cache_hit
    assert (record.width, record.height) == (20, 10)


def test_inspection_rejects_nonregular_sources(tmp_path):
    record = ResolutionInspector().inspect_one(tmp_path)
    assert record.state is ResolutionState.DIMENSIONS_UNAVAILABLE
    assert "not a regular source" in record.error


def test_inspection_rejects_redirected_source_before_decode(tmp_path):
    path = tmp_path / "source.png"
    _save_image(path)
    with (
        patch("core.resolution_policy._assert_unredirected", side_effect=RuntimeError("redirected source")),
        patch("core.resolution_policy.Image.open") as open_image,
    ):
        record = ResolutionInspector().inspect_one(path)
    open_image.assert_not_called()
    assert record.state is ResolutionState.DIMENSIONS_UNAVAILABLE
    assert "redirected source" in record.error


def test_inspection_rejects_over_40m_pixels_before_decode(tmp_path):
    path = tmp_path / "large.fake"
    path.write_bytes(b"synthetic")
    opened = MagicMock()
    opened.__enter__.return_value = opened
    opened.width, opened.height = 8000, 6000
    with patch("core.resolution_policy.Image.open", return_value=opened):
        record = ResolutionInspector().inspect_one(path)
    opened.load.assert_not_called()
    assert record.state is ResolutionState.DIMENSIONS_UNAVAILABLE
    assert "40 megapixel" in record.error


def test_inspect_stops_incrementally_on_cancellation_and_reports_progress(tmp_path):
    paths = [tmp_path / f"{index}.png" for index in range(4)]
    for path in paths:
        _save_image(path)
    progress = []

    records = ResolutionInspector().inspect(
        paths,
        cancelled=lambda: len(progress) >= 2,
        progress=lambda *values: progress.append(values),
    )

    assert len(records) == 2
    assert progress == [(1, 4, "0.png"), (2, 4, "1.png")]


def test_reclassification_filters_10k_cached_records_without_decoding(tmp_path):
    source = tmp_path / "one.png"
    _save_image(source, (100, 100))
    template = ResolutionInspector().inspect_one(source)
    records = [
        ResolutionRecord(**{**template.__dict__, "width": 1000 + index, "height": 1000,
                            "megapixels": (1000 + index) / 1000})
        for index in range(10_000)
    ]
    policy = ResolutionPolicy(lower_mp=3, upper_mp=9)

    with patch.object(Image, "open", side_effect=AssertionError("filter decoded an image")):
        below = filter_records(records, policy, [ResolutionState.BELOW_PREFERRED])

    assert len(below) == 2000
    assert all(record.state is ResolutionState.BELOW_PREFERRED for record in below)
