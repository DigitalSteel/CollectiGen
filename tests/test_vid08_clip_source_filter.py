"""VID-08: Browse video clips narrow by the recorded generation source.

The source key reuses the lineage fact the temporal companion already carries
and the cue the card already shows, so a filtered listing and its cards never
disagree. Unknown covers clips whose recorded source is absent or unreadable.
Filename search, paging membership and still-image behavior are unchanged, and
the filter itself opens no media bytes and writes nothing.
"""
from __future__ import annotations

from hashlib import sha256
import json
from time import perf_counter,sleep
from unittest.mock import Mock

import pytest
from PySide6.QtGui import QColor,QImage
from PySide6.QtWidgets import QApplication

from core import AppSettings,AppState,ImageWorkflowState,TagDatabase
from core.dataset_index import DatasetIndex
from core.library_media import discover_library_clips
from core.video_asset import VIDEO_ASSET_SCHEMA,VideoAssetRecord
from core.video_generation import Rational,TemporalTiming,VideoSourceAsset
from core.video_temporal import DerivedClipMapping,FrameCorrespondence
from qt_app import dataset_page as module


_RAW=b"\x00\x00\x00\x18ftypisom"+b"\x00"*24


def _asset(name,raw,*,frame_pts=(0,1,2),frame_count=3,duration_ticks=90):
    digest=sha256(raw).hexdigest()
    timing=TemporalTiming(Rational(1,30),0,frame_count,Rational(30,1),
        duration_ticks=duration_ticks,frame_pts=frame_pts)
    return digest,VideoSourceAsset("synthetic-"+name,digest,len(raw),"stream:0",
        timing,{"raw_probe_extension":{"kept":True}},
        {"decoder":"synthetic-test","full_decode_verified":False},"local_only")


def _generation(*,source_image="none"):
    generation={"job_id":"job","prompt_id":"prompt",
        "request_fingerprint":"a"*64,"graph_fingerprint":"b"*64,
        "request":{"mode":"i2v" if source_image=="image" else "t2v"},
        "resource_bindings":[{"role":"transformer","sha256":"c"*64}]}
    if source_image=="none":
        generation["source_image"]=None
    elif source_image=="image":
        generation["source_image"]={"sha256":"e"*64,"byte_length":4,
            "source_state_sha256":"f"*64,"original_lineage":{"kept":True}}
    elif source_image=="absent":
        pass
    else:
        generation["source_image"]=source_image
    return generation


def _clip(path,*,source_image="none",derivative=False):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_bytes(_RAW)
    digest,asset=_asset(path.name,_RAW)
    payload={"schema_id":VIDEO_ASSET_SCHEMA,"schema_version":1,
        "media_type":"video","sha256":digest,"byte_length":len(_RAW),
        "source_asset":asset.to_dict(),
        "generation":_generation(source_image=source_image),
        "output_receipt":{"path":str(path.parent/"receipt.json"),"sha256":"d"*64},
        "review_status":"needs_review",
        "temporal_knowledge":[],"temporal_captions":[]}
    if derivative:
        source_digest,source_asset=_asset("source-"+path.name,b"source-bytes",
            frame_pts=(0,1,2,3),frame_count=4,duration_ticks=120)
        mapping=DerivedClipMapping(source_asset,asset,1,3,0,2,
            "synthetic-test","8"*64,
            (FrameCorrespondence(0,(1,)),FrameCorrespondence(1,(2,))),
            {"recipe":{"operation":"trim"}})
        payload["generation"]["native_output"]={"path":"source",
            "sha256":source_digest,"byte_length":len(b"source-bytes"),
            "source_asset":source_asset.to_dict(),
            "recipe":{"operation":"trim"},
            "timeline":mapping.to_dict()}
        payload["generation"]["finishing"]={"schema_id":"synthetic-finishing",
            "operation":"trim","source_sha256":source_digest,
            "trim_receipt_sha256":"7"*64}
        payload["temporal_derivations"]=[mapping.to_dict()]
    (path.parent/(path.name+".video.json")).write_text(
        json.dumps(payload),encoding="utf-8")
    return path


def _row(root,name):
    inventory=discover_library_clips([root])
    return inventory.by_path()[str(root/name)]


# ---- core source key -------------------------------------------------------

def test_source_key_matches_the_cue_the_card_shows(tmp_path):
    library=tmp_path/"library"
    _clip(library/"text.mp4",source_image="none")
    _clip(library/"image.mp4",source_image="image")
    _clip(library/"trimmed.mp4",source_image="image",derivative=True)
    _clip(library/"absent.mp4",source_image="absent")

    assert _row(library,"text.mp4").generation_source=="text_to_video"
    assert _row(library,"image.mp4").generation_source=="image_to_video"
    assert _row(library,"trimmed.mp4").generation_source=="image_to_video"
    assert _row(library,"absent.mp4").generation_source=="unknown"
    # The visible cue is unchanged by the new key.
    assert _row(library,"trimmed.mp4").lineage_label=="Image-to-video (trimmed)"
    assert _row(library,"absent.mp4").lineage_label=="Lineage unknown"


def test_derivative_evidence_without_mapping_is_unknown_for_both(tmp_path):
    library=tmp_path/"library"
    clip=_clip(library/"orphan.mp4",source_image="none")
    companion=clip.with_name(clip.name+".video.json")
    payload=json.loads(companion.read_text(encoding="utf-8"))
    payload["generation"]["finishing"]={"operation":"trim"}
    companion.write_text(json.dumps(payload),encoding="utf-8")

    row=_row(library,"orphan.mp4")

    assert row.generation_source=="unknown"
    assert row.lineage_label=="Lineage unknown"


def test_unregistered_clip_is_unknown_source(tmp_path):
    library=tmp_path/"library"; library.mkdir()
    (library/"raw.mp4").write_bytes(b"\x00"*8)

    row=_row(library,"raw.mp4")

    assert row.generation_source=="unknown"
    assert row.lineage_label=="Lineage unknown"


# ---- ordinary Dataset Browse ----------------------------------------------

def _wait(app,predicate,seconds=20):
    deadline=perf_counter()+seconds
    while not predicate() and perf_counter()<deadline:
        app.processEvents(); sleep(.01)
    assert predicate()


def _teardown(page,state):
    page.request_background_shutdown()
    state.finish_long_operation("library")
    state.jobs.shutdown(wait=True)
    page.pool.waitForDone(5000)
    page.close(); QApplication.instance().processEvents()


def _page(tmp_path,monkeypatch):
    app=QApplication.instance() or QApplication([])
    library=tmp_path/"library"; library.mkdir()
    images=[]
    for index in range(2):
        image=library/f"still-{index:02d}.png"
        pixels=QImage(8,8,QImage.Format_RGB32); pixels.fill(QColor("#205072"))
        assert pixels.save(str(image))
        image.with_suffix(".tags.json").write_text('{"schema_version":6}',encoding="utf-8")
        images.append(image)
    clips=[_clip(library/"known-t2v.mp4",source_image="none"),
           _clip(library/"known-i2v.mp4",source_image="image"),
           _clip(library/"known-trimmed.mp4",source_image="image",derivative=True),
           _clip(library/"unknown.mp4",source_image="absent")]

    state=AppState(settings=AppSettings(),knowledge=TagDatabase(tmp_path/"tags.json"))
    profile=state.settings.select_library_root(library)
    dataset=state.dataset
    dataset.configure(state.settings.library_registry(),
        preferred_library_id=profile.stable_id,scope_library_ids=(profile.stable_id,))
    manager=dataset.manager(profile.stable_id)
    manager.root=library; manager.images=list(images)
    manager.index=DatasetIndex(library,tmp_path/"index")
    for image in images:
        manager.index.put(image,["synthetic"])
    dataset.set_library_availability(profile.stable_id,"current")
    ready=ImageWorkflowState("reviewed","#16a34a","Complete","Ready",100,True)
    monkeypatch.setattr(module.ImageWorkflowStateService,"assess",Mock(return_value=ready))

    page=module.DatasetPage(state,defer_expensive_initialization=True)
    page.resize(1600,1000); page.show()
    page.set_dataset(dataset)
    page.apply_filters(); page.apply_filters()
    _wait(app,page._dataset_search_results_ready,seconds=20)
    _wait(app,lambda:page.filtered==tuple(images))
    page.settings.gallery_page_size=12
    page.apply_filters()
    _wait(app,lambda:len(page.cards)==len(images)+len(clips))
    return app,page,state,library,clips,images


def _show_source(page,key):
    page.clip_source_filter.setCurrentIndex(page.clip_source_filter.findData(key))
    page.apply_filters()


def _clip_cards(page):
    return [path for path,card in page.cards.items() if card.is_clip()]


def test_source_filter_narrows_videos_and_clears(tmp_path,monkeypatch):
    app,page,state,library,clips,images=_page(tmp_path,monkeypatch)
    try:
        page.media_type_filter.setCurrentIndex(
            page.media_type_filter.findData("videos"))
        _wait(app,lambda:len(_clip_cards(page))==4)

        _show_source(page,"text_to_video")
        _wait(app,lambda:_clip_cards(page)==[str(clips[0])])

        _show_source(page,"image_to_video")
        _wait(app,lambda:sorted(_clip_cards(page))==sorted([str(clips[1]),str(clips[2])]))
        trimmed=page.cards[str(clips[2])]
        assert trimmed._clip_detail.endswith("Image-to-video (trimmed) · Needs review")

        _show_source(page,"unknown")
        _wait(app,lambda:_clip_cards(page)==[str(clips[3])])

        # The active source filter appears as a removable chip.
        chips=getattr(page.filter_panel,"_chips",{})
        assert "Video source" in chips

        page.clear_filters()
        _wait(app,lambda:len(_clip_cards(page))==4)
        assert page.clip_source_filter.currentData()=="all"
        # Clear All Filters also resets the media choice, as it always has.
        assert page.media_type()=="all"
    finally:
        _teardown(page,state)


def test_source_filter_keeps_filename_search_and_paging(tmp_path,monkeypatch):
    app,page,state,library,clips,images=_page(tmp_path,monkeypatch)
    try:
        page.media_type_filter.setCurrentIndex(
            page.media_type_filter.findData("videos"))
        _wait(app,lambda:len(_clip_cards(page))==4)

        page.search.setText("known-")
        _show_source(page,"image_to_video")
        _wait(app,lambda:sorted(_clip_cards(page))==sorted([str(clips[1]),str(clips[2])]))

        # A text-to-video filename under the image-to-video source yields none.
        page.search.setText("known-t2v")
        page.apply_filters()
        _wait(app,lambda:_clip_cards(page)==[])
        assert page._filtered_library_clips()==[]
        # The unknown source keeps only the clip whose filename also matches.
        page.search.setText("unknown")
        _show_source(page,"unknown")
        _wait(app,lambda:_clip_cards(page)==[str(clips[3])])

        # Paging membership follows the filtered listing, not the raw one.
        page.settings.gallery_page_size=12
        page.search.setText("")
        _show_source(page,"image_to_video")
        _wait(app,lambda:page._compose_media_page_paths([])==[clips[1],clips[2]])
        assert "2 matching video clip(s)" in page.result_label.text()
    finally:
        _teardown(page,state)


def test_source_filter_never_touches_stills_or_leaks_into_images(tmp_path,monkeypatch):
    app,page,state,library,clips,images=_page(tmp_path,monkeypatch)
    try:
        page.media_type_filter.setCurrentIndex(
            page.media_type_filter.findData("videos"))
        _show_source(page,"text_to_video")
        _wait(app,lambda:_clip_cards(page)==[str(clips[0])])

        # Images only: the source filter is hidden and reset, images untouched.
        page.media_type_filter.setCurrentIndex(
            page.media_type_filter.findData("images"))
        _wait(app,lambda:page.filtered==tuple(images))
        _wait(app,lambda:len(page.cards)==len(images))
        assert page.clip_source_filter_group.isHidden()
        assert page.clip_source_filter.currentData()=="all"
        assert sorted(str(path) for path in page.cards)==sorted(str(p) for p in images)

        # All media: the reset filter shows every still and every clip again.
        page.media_type_filter.setCurrentIndex(
            page.media_type_filter.findData("all"))
        _wait(app,lambda:len(page.cards)==len(images)+len(clips))
        assert page.clip_source_filter_group.isHidden() is False
    finally:
        _teardown(page,state)
