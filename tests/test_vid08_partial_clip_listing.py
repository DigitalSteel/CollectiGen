"""VID-08: an incomplete clip listing is not presented as an empty library."""
from __future__ import annotations

from hashlib import sha256
from time import perf_counter,sleep
from unittest.mock import Mock

import pytest
from PySide6.QtGui import QColor,QImage
from PySide6.QtWidgets import QApplication

from core import AppSettings,AppState,ImageWorkflowState,TagDatabase
from core.dataset_index import DatasetIndex
from core.library_media import discover_library_clips
from core.video_asset import VideoAssetRecord
from core.video_generation import Rational,TemporalTiming,VideoSourceAsset
from qt_app import dataset_page as module


def _clip(path):
    raw=b"\x00\x00\x00\x18ftypisom"+b"\x00"*24
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_bytes(raw)
    digest=sha256(raw).hexdigest()
    timing=TemporalTiming(Rational(1,30),0,3,Rational(30,1),
                          duration_ticks=90,frame_pts=(0,1,2))
    asset=VideoSourceAsset("synthetic-"+path.name,digest,len(raw),"stream:0",
        timing,{"raw_probe_extension":{"kept":True}},
        {"decoder":"synthetic-test","full_decode_verified":False},"local_only")
    VideoAssetRecord.from_descriptor({
        "media_type":"video","path":str(path),"sha256":digest,
        "byte_length":len(raw),"source_asset":asset.to_dict(),
        "generation":{"job_id":"job","prompt_id":"prompt",
            "request_fingerprint":"a"*64,"graph_fingerprint":"b"*64,
            "request":{"mode":"t2v"},
            "resource_bindings":[{"role":"transformer","sha256":"c"*64}],
            "source_image":None},
        "review_status":"needs_review",
        "output_receipt":{"path":str(path.parent/"receipt.json"),"sha256":"d"*64},
    }).write_new(path)
    return path


def _wait(app,predicate,seconds=8):
    deadline=perf_counter()+seconds
    while not predicate() and perf_counter()<deadline:
        app.processEvents(); sleep(.01)
    assert predicate()


# ---- core inventory honesty -------------------------------------------------

def test_unavailable_root_leaves_listing_incomplete_and_keeps_found_rows(tmp_path):
    library=tmp_path/"library"; library.mkdir()
    clip=_clip(library/"clip.mp4")
    missing=tmp_path/"gone"

    inventory=discover_library_clips([library,missing])

    assert [row.path for row in inventory.rows]==[clip]
    assert not inventory.complete
    assert any("unavailable" in issue for issue in inventory.issues)


def test_healthy_root_listing_stays_complete(tmp_path):
    library=tmp_path/"library"; library.mkdir()
    clip=_clip(library/"clip.mp4")

    inventory=discover_library_clips([library])

    assert [row.path for row in inventory.rows]==[clip]
    assert inventory.complete


def test_unreadable_folder_leaves_listing_incomplete(tmp_path,monkeypatch):
    import os as os_module
    library=tmp_path/"library"; library.mkdir()
    real_scandir=os_module.scandir

    class _Boom:
        def __enter__(self):
            raise OSError("denied")
        def __exit__(self,*_):
            return False

    def flaky(path):
        if str(path)==str(library):
            return _Boom()
        return real_scandir(path)

    monkeypatch.setattr(os_module,"scandir",flaky)
    inventory=discover_library_clips([library])

    assert not inventory.complete
    assert any("cannot be inspected" in issue for issue in inventory.issues)


# ---- ordinary Dataset UI ----------------------------------------------------

def _page(tmp_path,monkeypatch,stills=2):
    app=QApplication.instance() or QApplication([])
    library=tmp_path/"library"; library.mkdir()
    images=[]
    for index in range(stills):
        image=library/f"still-{index:02d}.png"
        pixels=QImage(8,8,QImage.Format_RGB32); pixels.fill(QColor("#205072"))
        assert pixels.save(str(image))
        image.with_suffix(".tags.json").write_text('{"schema_version":6}',encoding="utf-8")
        images.append(image)
    clip=_clip(library/"clip-a.mp4")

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
    page.apply_filters()
    page.apply_filters()
    _wait(app,page._dataset_search_results_ready,seconds=20)
    _wait(app,lambda:page.filtered==tuple(images))
    page.settings.gallery_page_size=12
    page.apply_filters()
    _wait(app,lambda:len(page.cards)==len(images)+1)
    return app,page,state,library,clip,images


def _teardown(page,state):
    page.request_background_shutdown()
    state.finish_long_operation("library")
    state.jobs.shutdown(wait=True)
    page.pool.waitForDone(5000)
    page.close(); QApplication.instance().processEvents()


def _notice_text(page):
    labels=[]
    for widget in (getattr(page,"clip_listing_notice_hint",None),
                   getattr(page,"clip_listing_notice_panel",None)):
        if widget is None: continue
        text=widget.text() if hasattr(widget,"text") else ""
        if text: labels.append(str(text))
    return " ".join(labels)


def test_videos_mode_reports_incomplete_listing_and_retry_recovery(tmp_path,monkeypatch):
    app,page,state,library,clip,images=_page(tmp_path,monkeypatch)
    try:
        missing=tmp_path/"gone"
        page._clip_roots=lambda:(library,missing)
        page.media_type_filter.setCurrentIndex(page.media_type_filter.findData("videos"))
        page._ensure_library_clips(force=True)
        page.render_page()
        _wait(app,lambda:len(page.cards)==1)

        assert page.media_type()=="videos"
        assert not page._library_clips_complete
        assert page.clip_listing_notice_row.isVisible()
        notice=_notice_text(page)
        assert "did not finish" in notice.lower()
        assert str(missing) not in notice and str(library) not in notice
        assert page.retry_clip_listing_button.isVisible()
        assert page.clip_listing_choose_button.isVisible()
        assert page.result_label.text()=="1 matching video clip(s) · clip listing did not finish"

        # No clip found at all because the only library is unavailable: the page
        # must not claim the library is empty, and must offer the retry.
        page._clip_roots=lambda:(missing,)
        page._ensure_library_clips(force=True)
        page.render_page()
        assert page.gallery._empty_widget is not None
        empty=page.gallery._empty_widget.text()
        assert "No video clips in the included libraries" not in empty
        assert "did not finish" in empty.lower()
        assert "retry" in empty.lower()
        assert page.clip_listing_notice_row.isVisible()

        # Deliberate recovery: the library comes back and Retry lists it.
        page._clip_roots=lambda:(library,)
        page.retry_clip_listing_button.click()
        _wait(app,lambda:len(page.cards)==1)
        assert page._library_clips_complete
        assert not page.clip_listing_notice_row.isVisible()
        assert page.result_label.text()=="1 matching video clip(s)"
    finally:
        _teardown(page,state)


def test_healthy_and_empty_videos_keep_the_plain_message(tmp_path,monkeypatch):
    app,page,state,library,clip,images=_page(tmp_path,monkeypatch)
    try:
        page.media_type_filter.setCurrentIndex(page.media_type_filter.findData("videos"))
        page.render_page()
        assert page._library_clips_complete
        assert not page.clip_listing_notice_row.isVisible()
        assert page.result_label.text()=="1 matching video clip(s)"

        empty_root=tmp_path/"empty"; empty_root.mkdir()
        page._clip_roots=lambda:(empty_root,)
        page._ensure_library_clips(force=True)
        page.render_page()
        assert page._library_clips_complete
        assert not page.clip_listing_notice_row.isVisible()
        assert page.result_label.text()=="No video clips in the included libraries."
        assert page.gallery._empty_widget.text().startswith(
            "No video clips in the included libraries."
        )
    finally:
        _teardown(page,state)


def test_all_mode_flags_incomplete_clips_without_hiding_stills(tmp_path,monkeypatch):
    app,page,state,library,clip,images=_page(tmp_path,monkeypatch)
    try:
        page._clip_roots=lambda:(library,tmp_path/"gone")
        page._ensure_library_clips(force=True)
        page.render_page()

        assert page.media_type()=="all"
        assert len(page.cards)==len(images)+1
        assert str(clip) in page.cards
        assert page.clip_listing_notice_row.isVisible()
        assert "incomplete" not in _notice_text(page).lower()
        assert "did not finish" in _notice_text(page).lower()
        assert page.result_label.text().endswith("clip listing did not finish")

        page._clip_roots=lambda:(tmp_path/"gone",)
        page._ensure_library_clips(force=True)
        page.render_page()
        _wait(app,lambda:len(page.cards)==len(images))
        assert page.clip_listing_notice_row.isVisible()
        assert page.result_label.text()=="2 matching image(s) · clip listing did not finish"
    finally:
        _teardown(page,state)
