"""Synthetic, pure temporal contract checks; no media files or runtime required."""
from fractions import Fraction

import pytest

from core.video_generation import (
    DerivedFrameReference, ImageSourceReference, Rational, TemporalTiming,
    VideoContractError, VideoGenerationRequest, VideoSourceAsset,
    duration_from_frame_pts, validate_frame_pts, validate_interval_scope,
)


SHA_A = "a" * 64
SHA_B = "b" * 64
SHA_C = "c" * 64


def _request(task="t2v", **changes):
    value = dict(task=task, model_resource_id="sha256:" + SHA_A,
        positive_prompt="a synthetic scene", negative_prompt="", goal="short clip",
        motion="slow orbit", camera="fixed", width=1280, height=704,
        frame_count=49, fps=Rational(24, 1), seed=42,
        source_image=ImageSourceReference(SHA_B, 123, SHA_C) if task == "i2v" else None)
    value.update(changes)
    return VideoGenerationRequest(**value)


def test_explicit_t2v_i2v_and_exact_requested_duration():
    t2v = _request()
    i2v = _request("i2v")
    assert t2v.requested_duration == Fraction(49, 24)
    assert i2v.source_image.sha256 == SHA_B
    assert VideoGenerationRequest.from_dict(t2v.to_dict()).to_dict() == t2v.to_dict()
    assert VideoGenerationRequest.from_dict(i2v.to_dict()).to_dict() == i2v.to_dict()
    with pytest.raises(VideoContractError, match="exact source"):
        _request("i2v", source_image=None)
    with pytest.raises(VideoContractError, match="cannot silently"):
        _request("t2v", source_image=ImageSourceReference(SHA_B, 123, SHA_C))
    with pytest.raises(VideoContractError, match="silent"):
        _request(audio_policy="audio")


def test_vfr_pts_are_exact_and_duration_needs_endpoint():
    timing = TemporalTiming(Rational(1, 90_000), 9000, 3, Rational(30, 1),
        average_fps=Rational(2997, 100), duration_ticks=12_012,
        frame_pts=(9000, 12003, 18009))
    assert tuple(timing.seconds_at(pts) for pts in timing.frame_pts) == (
        Fraction(0), Fraction(1001, 30_000), Fraction(3003, 30_000))
    assert timing.duration == Fraction(1001, 7500)
    assert duration_from_frame_pts(timing.frame_pts, timing, final_duration_ticks=3003) == timing.duration
    assert validate_interval_scope(12003, 18009, timing) == (12003, 18009)
    unknown_end = TemporalTiming(Rational(1, 90_000), 9000, 3,
        Rational(30, 1), frame_pts=(9000, 12003, 18009))
    assert unknown_end.duration is None
    assert duration_from_frame_pts(unknown_end.frame_pts, unknown_end,
        final_duration_ticks=3003) == Fraction(1001, 7500)
    with pytest.raises(VideoContractError, match="endpoint or final"):
        duration_from_frame_pts(unknown_end.frame_pts, unknown_end)
    with pytest.raises(VideoContractError, match="verified stream endpoint"):
        validate_interval_scope(9000, 12003, unknown_end)
    assert validate_frame_pts((9000, 12003, 18009), start_pts=9000,
        end_pts=21012, final_duration_ticks=3003) == (9000, 12003, 18009)


@pytest.mark.parametrize("pts", [(9000, 9000), (9000, 8000), (8999, 10000), (9000, 22000)])
def test_ambiguous_or_outside_pts_refused(pts):
    with pytest.raises(VideoContractError):
        validate_frame_pts(pts, start_pts=9000, end_pts=21012)


def test_half_open_interval_and_rational_validation():
    timing = TemporalTiming(Rational(1, 1000), -10, 2, Rational(25, 1), duration_ticks=80)
    assert validate_interval_scope(-10, 70, timing) == (-10, 70)
    for start, end in ((-11, 10), (10, 10), (10, 71)):
        with pytest.raises(VideoContractError):
            validate_interval_scope(start, end, timing)
    for numerator, denominator in ((0, 1), (1, 0), (-1, 100), (1.0, 2)):
        with pytest.raises(VideoContractError):
            Rational(numerator, denominator)
    with pytest.raises(VideoContractError, match="Final frame duration"):
        validate_frame_pts((0, 10), start_pts=0, end_pts=20, final_duration_ticks=9)
    with pytest.raises(VideoContractError, match="integer"):
        Rational(2**64, 1)


def test_source_and_derived_frame_unknown_fields_round_trip_without_flattening():
    timing = TemporalTiming.from_dict({"time_base": {"numerator": 1, "denominator": 1000, "future": "kept"},
        "start_pts": 0, "frame_count": 2, "nominal_fps": {"numerator": 25, "denominator": 1},
        "duration_ticks": 80, "frame_pts": [0, 40], "future_timing": [1, 2]})
    asset = VideoSourceAsset.from_dict({"asset_id": "asset-1", "sha256": SHA_A,
        "byte_length": 321, "stream_id": "v:0", "timing": timing.to_dict(),
        "raw_metadata": {"opaque": {"nested": ["preserve"]}},
        "probe_provenance": {"tool": "synthetic"}, "privacy_disposition": "local_only",
        "future_asset": {"exact": True}})
    frame = DerivedFrameReference.from_dict({"source_asset_id": asset.asset_id,
        "source_sha256": SHA_A, "stream_id": "v:0", "pts": 40, "ordinal": 1,
        "decoder_id": "synthetic-decoder-v1", "transform_sha256": SHA_B,
        "output_sha256": SHA_C, "future_frame": "kept"})
    assert VideoSourceAsset.from_dict(asset.to_dict()).to_dict() == asset.to_dict()
    assert DerivedFrameReference.from_dict(frame.to_dict()).to_dict() == frame.to_dict()
    assert asset.to_dict()["schema_id"] == "collectigen.video-source.v1"
    assert frame.to_dict()["schema_id"] == "collectigen.video-frame-reference.v1"
    assert timing.to_dict()["schema_id"] == "collectigen.video-timing.v1"
    assert asset.to_dict()["raw_metadata"] == {"opaque": {"nested": ["preserve"]}}
    assert timing.to_dict()["time_base"]["future"] == "kept"
    with pytest.raises(VideoContractError, match="finite JSON"):
        VideoSourceAsset(asset.asset_id, asset.sha256, asset.byte_length, asset.stream_id,
            timing, {"invalid": float("nan")}, {}, "local_only")


def test_request_unknown_fields_and_future_schema_stay_inspectable():
    original = _request("i2v").to_dict()
    original["future_plan"] = {"raw": [1, "keep"]}
    original["source_image"]["future_source"] = "keep"
    original["fps"]["future_fps"] = True
    restored = VideoGenerationRequest.from_dict(original)
    assert restored.to_dict() == original
    future = {**original, "schema_version": 2, "task": "future-video-mode"}
    parsed = VideoGenerationRequest.from_dict(future)
    assert not parsed.schema_supported and parsed.to_dict() == future
    unknown_capability = {**original, "task": "future-video-mode"}
    assert not VideoGenerationRequest.from_dict(unknown_capability).schema_supported
    unknown_schema = {**original, "schema_id": "future.video.v1"}
    assert not VideoGenerationRequest.from_dict(unknown_schema).schema_supported
    assert _request().schema_supported


@pytest.mark.parametrize("change", [
    {"model_resource_id": "sha256:" + "x" * 64}, {"width": 0},
    {"height": 9000}, {"frame_count": 0}, {"frame_count": 1001},
    {"fps": Rational(241, 1)}, {"seed": -1},
])
def test_request_refuses_invalid_identity_or_bounds(change):
    with pytest.raises(VideoContractError):
        _request(**change)
