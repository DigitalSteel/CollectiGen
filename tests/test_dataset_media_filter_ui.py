"""Ordinary Dataset paging keeps still images and video clips isolated."""
from __future__ import annotations

from hashlib import sha256
from time import perf_counter,sleep
from unittest.mock import Mock

import pytest
from PySide6.QtGui import QColor,QImage
from PySide6.QtWidgets import QApplication

from core import AppSettings,AppState,ImageWorkflowState,TagDatabase
from core.dataset_index import DatasetIndex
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


def test_clip_thumbnail_task_never_opens_video_bytes(tmp_path,monkeypatch):
    from qt_app import gallery as gallery_module
    clip=_clip(tmp_path/"clip.mp4")
    opened=[]
    real=gallery_module.QImage
    def spy(value=None):
        opened.append(value)
        return real() if value is None else real(value)
    monkeypatch.setattr(gallery_module,"QImage",spy)
    task=gallery_module.ThumbnailTask(clip,1)
    task.run()
    assert str(clip) not in opened


def test_dataset_media_filter_pages_images_and_videos_separately(tmp_path,monkeypatch):
    app=QApplication.instance() or QApplication([])
    library=tmp_path/"library"; library.mkdir()
    stills=[]
    for index in range(13):
        image=library/f"still-{index:02d}.png"
        pixels=QImage(8,8,QImage.Format_RGB32); pixels.fill(QColor("#205072"))
        assert pixels.save(str(image))
        image.with_suffix(".tags.json").write_text('{"schema_version":6}',encoding="utf-8")
        stills.append(image)
    clips=[_clip(library/"clip-a.mp4"),_clip(library/"nested"/"clip-b.mp4")]

    state=AppState(settings=AppSettings(),knowledge=TagDatabase(tmp_path/"tags.json"))
    profile=state.settings.select_library_root(library)
    dataset=state.dataset
    dataset.configure(state.settings.library_registry(),
        preferred_library_id=profile.stable_id,scope_library_ids=(profile.stable_id,))
    manager=dataset.manager(profile.stable_id)
    manager.root=library; manager.images=list(stills)
    manager.index=DatasetIndex(library,tmp_path/"index")
    for image in stills:
        manager.index.put(image,["synthetic"])
    dataset.set_library_availability(profile.stable_id,"current")
    ready=ImageWorkflowState("reviewed","#16a34a","Complete","Ready",100,True)
    monkeypatch.setattr(module.ImageWorkflowStateService,"assess",Mock(return_value=ready))

    page=module.DatasetPage(state,defer_expensive_initialization=True)
    page.resize(1600,1000); page.show()
    try:
        page.set_dataset(dataset)
        page.apply_filters()
        page.apply_filters()
        _wait(app,page._dataset_search_results_ready,seconds=20)
        _wait(app,lambda:page.filtered==tuple(stills))
        page.settings.gallery_page_size=12
        page.apply_filters()
        _wait(app,lambda:len(page.cards)==12)

        assert page.media_type()=="all"
        assert len(page._library_clips)==2
        assert len(page._clip_by_path)==2
        assert len(page._compose_media_page_paths(page.filtered))==15
        assert page.page_label.text()=="Page 1 of 2"
        page.change_page(1)
        _wait(app,lambda:len(page.cards)==3)
        assert len(page.cards)==3
        page.change_page(-1)
        _wait(app,lambda:len(page.cards)==12)

        page.mark_batch_image(str(stills[0]),True)
        page.media_type_filter.setCurrentIndex(page.media_type_filter.findData("videos"))
        page.render_page()
        _wait(app,lambda:len(page.cards)==2)
        assert page.media_type()=="videos"
        assert all(card.is_clip() for card in page.cards.values())
        assert page.result_label.text()=="2 matching video clip(s)"
        assert page.page_label.text()=="Page 1 of 1"
        assert page.select_page_button.text()=="Select Page (0)"
        assert page.batch_selected=={str(stills[0])}
        assert all(card._file_actions==() and not card.mark.isEnabled()
                   for card in page.cards.values())

        page.media_type_filter.setCurrentIndex(page.media_type_filter.findData("images"))
        page.render_page()
        _wait(app,lambda:len(page.cards)==12)
        assert len(page.cards)==12 and not any(card.is_clip() for card in page.cards.values())
        assert page.result_label.text()=="13 matching image(s)"
        assert page.batch_selected=={str(stills[0])}

        page.media_type_filter.setCurrentIndex(page.media_type_filter.findData("videos"))
        page.render_page()
        _wait(app,lambda:len(page.cards)==2)
        clip_card=page.cards[str(clips[0])]
        assert clip_card.is_clip()
        assert "Video clip" in clip_card.preview.text()

        opened=Mock(return_value=None)
        monkeypatch.setattr(page,"open_library_clip",opened)
        page.inspect_image(str(clips[0]))
        opened.assert_called_once_with(str(clips[0]))
        page.edit_gallery_image(str(clips[0]))
        assert opened.call_count==2
        assert page.current_path is None
    finally:
        page.request_background_shutdown()
        state.finish_long_operation("library")
        state.jobs.shutdown(wait=True)
        page.pool.waitForDone(5000)
        page.close(); app.processEvents()
