"""Synthetic mixed-library clip discovery for ordinary paged browsing."""
from __future__ import annotations

import hashlib

from core.library_media import discover_library_clips
from core.video_asset import VideoAssetRecord
from core.video_generation import Rational,TemporalTiming,VideoSourceAsset


def _registered_clip(path):
    raw=b"\x00\x00\x00\x18ftypisom"+b"\x00"*24
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_bytes(raw)
    digest=hashlib.sha256(raw).hexdigest()
    timing=TemporalTiming(
        Rational(1,30),0,3,Rational(30,1),duration_ticks=90,
        frame_pts=(0,1,2),
    )
    asset=VideoSourceAsset(
        "synthetic-"+path.name,digest,len(raw),"stream:0",timing,
        {"raw_probe_extension":{"kept":True}},
        {"decoder":"synthetic-test","full_decode_verified":False},
        "local_only",
    )
    VideoAssetRecord.from_descriptor({
        "media_type":"video","path":str(path),"sha256":digest,
        "byte_length":len(raw),"source_asset":asset.to_dict(),
        "generation":{"job_id":"job","prompt_id":"prompt",
            "request_fingerprint":"a"*64,"graph_fingerprint":"b"*64,
            "request":{"mode":"t2v"},
            "resource_bindings":[{"role":"transformer","sha256":"c"*64}],
            "source_image":None},
        "review_status":"needs_review",
        "output_receipt":{"path":str(path.parent/"receipt.json"),
            "sha256":"d"*64},
    }).write_new(path)
    return path


def test_mixed_library_keeps_registered_and_unregistered_clips(tmp_path):
    root=tmp_path/"library"; root.mkdir()
    (root/"still.png").write_bytes(b"synthetic still")
    first=_registered_clip(root/"clip-a.mp4")
    second=_registered_clip(root/"nested"/"clip-b.mp4")
    raw=root/"nested"/"raw.mp4"
    raw.write_bytes(b"\x00\x00\x00\x18ftypisom"+b"0"*24)
    (root/".dtrash").mkdir(); (root/".dtrash"/"ignored.mp4").write_bytes(b"x")

    inventory=discover_library_clips([root])

    assert inventory.complete and not inventory.issues
    rows={row.path:row for row in inventory.rows}
    assert set(rows)=={first,second,raw}
    assert rows[first].supported and rows[first].review_status=="needs_review"
    assert rows[first].duration_label=="0:03"
    assert rows[first].review_label=="Needs review"
    assert not rows[raw].supported and rows[raw].review_status=="unregistered"
    assert rows[raw].duration_label=="Duration unknown"
    assert [row.path for row in inventory.rows]==sorted(
        (first,second,raw),key=lambda path:str(path).casefold()
    )


def test_unreadable_companion_stays_visible_as_attention(tmp_path):
    root=tmp_path/"library"; root.mkdir()
    clip=root/"broken.mp4"; clip.write_bytes(b"\x00"*8)
    (root/"broken.mp4.video.json").write_text("{not json",encoding="utf-8")

    inventory=discover_library_clips([root])

    assert [row.path for row in inventory.rows]==[clip]
    assert not inventory.rows[0].supported
    assert inventory.rows[0].review_status=="invalid"
    assert any("broken.mp4.video.json" in issue for issue in inventory.issues)


def test_limit_is_bounded_and_reports_partial_listing(tmp_path):
    root=tmp_path/"library"; root.mkdir()
    for name in ("a.mp4","b.mp4","c.mp4"):
        (root/name).write_bytes(b"\x00"*8)

    inventory=discover_library_clips([root],limit=2)

    assert len(inventory.rows)==2
    assert not inventory.complete
    assert any("limit" in issue.lower() for issue in inventory.issues)


def test_overlapping_roots_do_not_duplicate_a_clip(tmp_path):
    root=tmp_path/"library"; nested=root/"nested"; nested.mkdir(parents=True)
    clip=_registered_clip(nested/"clip.mp4")

    inventory=discover_library_clips([root,nested])

    assert [row.path for row in inventory.rows]==[clip]
