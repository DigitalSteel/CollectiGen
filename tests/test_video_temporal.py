"""Synthetic, exact temporal lineage and split-group contract tests."""
from __future__ import annotations

from copy import deepcopy

import pytest

from core.video_asset import VideoAssetRecord
from core.video_generation import Rational, TemporalTiming, VideoContractError, VideoSourceAsset
from core.video_temporal import (
    DerivedClipMapping, FrameCorrespondence, SplitCandidate,
    VideoTrainingProjection, transitive_split_groups,
)


def _asset(digest: str, asset_id: str, pts: tuple[int, ...]) -> VideoSourceAsset:
    timing = TemporalTiming(Rational(1, 30000), 9000, len(pts), Rational(30, 1),
                            duration_ticks=6000, frame_pts=pts,
                            extra_fields={"timing_future": {"exact": True}})
    return VideoSourceAsset(asset_id, digest, 91, "stream:0", timing,
                            {"raw": ["retained"]}, {"decoder": "synthetic"}, "local_only",
                            {"source_future": "retained"})


def _mapping() -> DerivedClipMapping:
    source = _asset("a" * 64, "source", (9000, 10001, 13007))
    output = _asset("b" * 64, "output", (9000, 10500, 14000))
    return DerivedClipMapping(
        source, output, 9000, 15000, 9000, 15000, "decoder:exact", "c" * 64,
        (FrameCorrespondence(9000, (9000,), {"future_frame": 1}),
         FrameCorrespondence(10500, (10001,)),
         FrameCorrespondence(14000, (10001, 13007))),
        {"future_mapping": {"crop": "explicit"}},
    )


def test_derivative_round_trip_exact_vfr_correspondence_and_unknowns():
    mapping = _mapping()
    payload = mapping.to_dict()
    assert DerivedClipMapping.from_dict(payload).to_dict() == payload
    assert payload["frames"][2]["source_pts"] == [10001, 13007]
    assert payload["source_asset"]["timing"]["frame_pts"] == [9000, 10001, 13007]
    assert payload["future_mapping"] == {"crop": "explicit"}


@pytest.mark.parametrize("mutation", [
    lambda value: value["frames"][1].update(source_pts=[10000]),
    lambda value: value["frames"][1].update(output_pts=11000),
    lambda value: value["frames"].pop(),
    lambda value: value.update(source_end_pts=13007),
    lambda value: value.update(schema_version=2),
])
def test_derivative_rejects_unobserved_out_of_timeline_or_partial_mapping(mutation):
    payload = _mapping().to_dict()
    mutation(payload)
    with pytest.raises((VideoContractError, ValueError)):
        DerivedClipMapping.from_dict(payload)


def test_companion_optional_derivative_binds_exact_output_identity():
    mapping = _mapping()
    output = mapping.output_asset
    descriptor = {
        "media_type": "video", "review_status": "needs_review", "sha256": output.sha256,
        "byte_length": output.byte_length, "source_asset": output.to_dict(),
        "generation": {"job_id": "synthetic"}, "output_receipt": {"sha256": "d" * 64},
    }
    record = VideoAssetRecord.from_descriptor(descriptor)
    assert record.temporal_derivations == ()
    payload = record.to_dict()
    payload["temporal_derivations"] = [mapping.to_dict()]
    assert VideoAssetRecord.from_dict(payload).temporal_derivations[0].to_dict() == mapping.to_dict()
    stale = deepcopy(payload)
    stale["temporal_derivations"][0]["output_asset"]["sha256"] = "e" * 64
    with pytest.raises(ValueError, match="differs from the companion"):
        VideoAssetRecord.from_dict(stale)
    future = deepcopy(payload)
    future["temporal_derivations"][0]["schema_version"] = 2
    opaque = VideoAssetRecord.from_dict(future)
    assert not opaque.supported and opaque.to_dict() == future


def test_transitive_split_chain_same_clip_derivative_duplicate_and_alias():
    candidates = (
        SplitCandidate("a", "1" * 64, "a" * 64),
        SplitCandidate("b", "2" * 64, "a" * 64),  # disjoint intervals from same clip
        SplitCandidate("c", "3" * 64, "2" * 64),  # derivative of b
        SplitCandidate("d", "4" * 64, "d" * 64, ("3" * 64,)),  # known duplicate
        SplitCandidate("e", "5" * 64, "e" * 64, ("f" * 64,)),
    )
    groups = transitive_split_groups(tuple(reversed(candidates)))
    assert tuple(group.member_ids for group in groups) == (("a", "b", "c", "d"), ("e",))
    assert all(group.unknown_similarity_unresolved for group in groups)
    with pytest.raises(VideoContractError, match="unique"):
        transitive_split_groups((candidates[0], candidates[0]))


def test_training_projection_keeps_full_knowledge_order_and_loss_without_admission():
    mapping = _mapping()
    projection = VideoTrainingProjection(
        mapping.source_asset, 9000, 15000, mapping.output_asset.sha256, mapping,
        {"profile_id": "caption", "profile_version": 1, "future_profile": 7},
        ({"scope": {"kind": "interval", "start_pts": 9000, "end_pts": 10001}, "text": "first"},
         {"scope": {"kind": "frame", "pts": 13007}, "text": "second"}),
        ({"fact": "retained and not silently projected", "review": "confirmed"},),
        {"omitted": ["uncertain motion"]}, "wan22", "lora", "group-a",
        {"future_manifest": {"kept": True}},
    )
    payload = projection.to_dict()
    assert VideoTrainingProjection.from_dict(payload).to_dict() == payload
    assert [segment["text"] for segment in payload["ordered_scopes"]] == ["first", "second"]
    stale = deepcopy(payload)
    stale["sample_sha256"] = "f" * 64
    with pytest.raises(VideoContractError, match="stale"):
        VideoTrainingProjection.from_dict(stale)
    invalid = deepcopy(payload)
    invalid["ordered_scopes"][0]["scope"]["end_pts"] = 16000
    with pytest.raises(VideoContractError):
        VideoTrainingProjection.from_dict(invalid)
