import threading
import time
from pathlib import Path
from types import MethodType,SimpleNamespace
from unittest.mock import Mock

import pytest

from core.background_jobs import BackgroundJobManager


def test_progress_bar_can_name_work_units_and_image_scope(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication,QProgressBar
    from qt_app.components import set_progress_bar

    app=QApplication.instance() or QApplication([])
    bar=QProgressBar()

    set_progress_bar(
        bar,6,31_730,detail="Checking image 6 of 7,931",
        unit="work steps",scope="7,931 images",
    )

    assert bar.format()=="0%  •  6 of 31,730 work steps  •  7,931 images"
    assert bar.toolTip()=="Checking image 6 of 7,931"
    bar.close(); app.processEvents()


@pytest.mark.parametrize("updates_enabled",[True,False])
def test_progress_phase_update_preserves_signals_and_owner_paint_state(monkeypatch,updates_enabled):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication,QProgressBar
    from qt_app.components import set_progress_bar

    app=QApplication.instance() or QApplication([])
    bar=QProgressBar(); values=[]
    bar.valueChanged.connect(values.append)
    bar.setUpdatesEnabled(updates_enabled)
    set_progress_bar(bar,3,5,detail="Three complete")
    assert (bar.value(),bar.maximum(),bar.format())==(3,5,"60%  •  3 of 5")
    assert values[-1]==3
    set_progress_bar(bar,unknown_text="Checking…",detail="No total yet")
    assert (bar.value(),bar.maximum(),bar.format())==(0,100,"Checking…")
    assert bar.toolTip()=="No total yet"
    assert values[-1]==0
    assert bar.updatesEnabled()==updates_enabled
    bar.close(); app.processEvents()


def test_ingest_recheck_progress_explains_aggregate_count(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication,QLabel,QProgressBar
    from qt_app.ingest_page import IngestPage

    app=QApplication.instance() or QApplication([])
    progress=QProgressBar()
    label=QLabel("Selected: 3")
    footer_status=QLabel()
    page=Mock()
    page.state=Mock()
    page.selection_label=label
    page.batch_summary=footer_status
    page.batch_progress=progress
    page._batch_progress_unit="work steps"
    page._batch_progress_scope="7,931 images"

    IngestPage._batch_progress(page,6,31_730,"Checking image 6 of 7,931: example.png")

    assert progress.format()=="0%  •  6 of 31,730 work steps  •  7,931 images"
    assert "file checks and enabled AI model passes" in progress.toolTip()
    assert label.text()=="Selected: 3"
    assert footer_status.text()=="Checking image 6 of 7,931: example.png"
    page.state.update_long_operation.assert_called_once_with(
        "ingest",6,31_730,"Checking image 6 of 7,931: example.png",
    )
    progress.close(); label.close(); footer_status.close(); app.processEvents()


def test_ingest_inventory_scan_activity_uses_footer_not_gallery_count(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication,QLabel,QProgressBar
    from qt_app.ingest_page import IngestPage

    app=QApplication.instance() or QApplication([])
    count=QLabel("17 incoming")
    footer_status=QLabel()
    page=SimpleNamespace(count=count,batch_summary=footer_status,state_progress=QProgressBar())

    IngestPage._incoming_scan_progress(page,5,0,"five.png")

    assert count.text()=="17 incoming"
    assert footer_status.text()=="Scanning incoming images • 5 found"
    assert "Found 5" in page.state_progress.format()
    count.close(); footer_status.close(); page.state_progress.close(); app.processEvents()


def test_ingest_gallery_retains_static_counts_while_ratings_are_checked(monkeypatch,tmp_path):
    from qt_app import ingest_page as module

    image=tmp_path/"incoming.png"; image.write_bytes(b"synthetic")
    gallery=Mock(); gallery.cards=[]
    page=SimpleNamespace(
        _available_paths=Mock(return_value=([image],[],1)),
        settings=SimpleNamespace(
            gallery_page_size=24,gallery_card_width=180,
            gallery_hidden_ratings=True,gallery_content_level="safe",
            gallery_blur_unknown=True,ingest_directory=str(tmp_path),
        ),
        page=0,current_path=image,current_record=object(),review_panel=Mock(),
        _queue_responsive_layout=Mock(),gallery_columns=Mock(return_value=3),
        gallery=gallery,selected=set(),_configure_gallery_card=Mock(),
        content_ratings_requested=Mock(),images=[image],count=Mock(),page_label=Mock(),
        previous=Mock(),next=Mock(),gallery_density=Mock(),state_filter=None,
        state_filter_control=Mock(),select_page_button=Mock(),select_all_button=Mock(),
        selection_header=Mock(),batch_actions=Mock(),organize_button=Mock(),
        _update_stage_tab_counts=Mock(),update_selection=Mock(),
        _scan_visible_states_if_idle=Mock(),
    )
    monkeypatch.setattr(module,"content_safety_policy",lambda:SimpleNamespace(unclassified=lambda values:list(values)))
    monkeypatch.setattr(module.IngestPage,"current_stage",staticmethod(lambda _page:"all"))
    monkeypatch.setattr(module.QTimer,"singleShot",lambda *_args:None)

    module.IngestPage.render_page(page)

    assert page.count.setText.call_args.args[0]=="1 incoming"
    assert gallery.set_paths.call_args.kwargs["empty_text"]==(
        "Protected unknown previews remain blurred until their content rating is available."
    )

    page._available_paths.return_value=([],[],1)
    module.IngestPage.render_page(page)
    assert page.count.setText.call_args.args[0]=="0 matching • 1 incoming"
    assert page.page_label.setText.call_args.args[0]=="No images on this page"

    # A stage is a separate population, not a narrowed result. Only a filter
    # within that stage needs an additional matching count beside the total.
    page.images=[image,tmp_path/"another-stage.png"]
    monkeypatch.setattr(module.IngestPage,"current_stage",staticmethod(lambda _page:"unprepared"))
    monkeypatch.setattr(module.IngestPage,"_ordering_projection",staticmethod(
        lambda _page:SimpleNamespace(stage_counts={"unprepared":1}),
    ))
    page._available_paths.return_value=([image],[],2)
    module.IngestPage.render_page(page)
    assert page.count.setText.call_args.args[0]=="2 incoming"
    page._available_paths.return_value=([],[],2)
    module.IngestPage.render_page(page)
    assert page.count.setText.call_args.args[0]=="0 matching • 2 incoming"

    page.images=[]
    page._loaded_folder=str(tmp_path.resolve())
    page._scan_task=None
    page._attention_report=SimpleNamespace(items=())
    page.filter_panel=Mock()
    page.summary_visibility_button=Mock()
    page._summary_visible=True
    page._available_paths.return_value=([],[],0)
    monkeypatch.setattr(module.IngestPage,"current_stage",staticmethod(lambda _page:"all"))
    module.IngestPage.render_page(page)
    assert page.count.setText.call_args.args[0]==(
        "0 incoming"
    )
    assert gallery.set_paths.call_args.kwargs["empty_text"]==(
        "Add images to prepare and review them before moving them into your library. "
        "Choose Add Images… above. If you placed files in the Ingest folder yourself, "
        "choose Scan Again."
    )
    page.filter_panel.setVisible.assert_called_with(False)
    page.summary_visibility_button.setEnabled.assert_called_with(False)

    page._attention_report.items=("Synthetic scan issue",)
    module.IngestPage.render_page(page)
    page.filter_panel.setVisible.assert_called_with(True)
    page.summary_visibility_button.setEnabled.assert_called_with(True)
    page._attention_report.items=()

    page.settings.ingest_directory=""
    module.IngestPage.render_page(page)
    assert page.count.setText.call_args.args[0]==(
        "Choose an Ingest folder • no application files are scanned"
    )
    assert gallery.set_paths.call_args.kwargs["empty_text"]==(
        "Choose Ingest Folder… on this page before adding images."
    )
    page.filter_panel.setVisible.assert_called_with(False)
    page.summary_visibility_button.setEnabled.assert_called_with(False)

    page.settings.ingest_directory=str(tmp_path)
    page.images=[image]
    page._available_paths.return_value=([image],[],1)
    module.IngestPage.render_page(page)
    page.filter_panel.setVisible.assert_called_with(True)
    page.summary_visibility_button.setEnabled.assert_called_with(True)


def test_ingest_first_visit_scans_but_repeat_visit_does_not_watch_external_additions(tmp_path):
    from qt_app.ingest_page import IngestPage

    page=SimpleNamespace(
        settings=SimpleNamespace(ingest_directory=str(tmp_path)),
        images=[],_loaded_folder="",scan=Mock(),
    )
    IngestPage.activate(page)
    page.scan.assert_called_once_with(automatic=False,full_readiness=False)

    page._loaded_folder=str(tmp_path.resolve())
    page.scan.reset_mock()
    IngestPage.activate(page)
    page.scan.assert_not_called()


def test_ingest_groups_one_systemic_error_instead_of_repeating_every_filename():
    from qt_app.ingest_page import _group_batch_errors

    errors=[
        f"{index}.png: The NVIDIA AI runtime could not start."
        for index in range(24)
    ]

    assert _group_batch_errors(errors)==[
        "24 images: The NVIDIA AI runtime could not start.",
    ]


def _wait_for_qt(app,predicate,timeout=2.0):
    deadline=time.monotonic()+timeout
    while time.monotonic()<deadline:
        app.processEvents()
        if predicate():return True
        time.sleep(0.01)
    app.processEvents()
    return bool(predicate())


def test_ingest_inventory_uses_a_coordinator_owned_io_job(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication,QLabel,QProgressBar,QPushButton
    from qt_app.ingest_page import IngestPage

    app=QApplication.instance() or QApplication([])
    root=tmp_path/"incoming"; root.mkdir()
    for name in ("one.png","two.jpg"):
        (root/name).write_bytes(b"synthetic")
    manager=BackgroundJobManager(limits={"io":1})
    completed=Mock()
    page=SimpleNamespace(
        _scan_task=None,_batch_task=None,_state_scan_task=None,
        _state_scan_generation=0,_state_scan_restart_requested=False,
        settings=SimpleNamespace(ingest_directory=str(root)),
        state=SimpleNamespace(jobs=manager,duplicates=Mock()),
        images=[root/"previous.png"],
        refresh_button=QPushButton(),count=QLabel(),state_progress=QProgressBar(),
        _incoming_scan_progress=Mock(),_incoming_scan_complete=completed,
        _incoming_scan_failed=Mock(),_incoming_scan_cancelled=Mock(),
    )

    IngestPage.scan(page)
    page.state.duplicates.invalidate_badges.assert_called_once_with(page.images)
    task=page._scan_task; job=manager.get(task.job_id)

    assert job is not None and job.resource=="io" and not job.external
    assert job.key.startswith("ingest-inventory:")
    assert _wait_for_qt(app,lambda:completed.called)
    images=completed.call_args.args[2]
    assert {Path(value).name for value in images}=={"one.png","two.jpg"}
    manager.shutdown(wait=True)


def test_unconfigured_ingest_folder_never_resolves_to_the_application_directory(
    monkeypatch,
):
    from qt_app.ingest_page import IngestPage

    page=SimpleNamespace(
        settings=SimpleNamespace(ingest_directory=""),
        images=[],selected=set(),page=0,_loaded_folder="",_state_cache={},
        _scan_task=None,_batch_task=None,scan=Mock(),
    )

    IngestPage.activate(page,automatic=True)

    page.scan.assert_not_called()
    with monkeypatch.context() as scoped:
        notice=Mock()
        scoped.setattr("qt_app.ingest_page.QMessageBox.information",notice)
        IngestPage.scan(page)
    notice.assert_called_once()
    assert page.images==[] and page._loaded_folder==""


def test_ingest_state_scan_coalesces_covered_and_new_discovery(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication,QLabel,QProgressBar
    from qt_app.ingest_page import IngestPage

    app=QApplication.instance() or QApplication([])
    image=tmp_path/"incoming.png"; image.write_bytes(b"synthetic")
    untouched=tmp_path/"untouched.png"; untouched.write_bytes(b"synthetic")
    manager=BackgroundJobManager(limits={"io":1})
    started=threading.Event(); release=threading.Event(); calls=[]
    def compute(path):
        calls.append(path)
        if len(calls)==1:
            started.set(); assert release.wait(2)
            return "stale"
        return "current"
    page=SimpleNamespace(
        images=[image,untouched],_state_scan_generation=0,_state_scan_task=None,
        _state_scan_restart_requested=False,_state_scan_missing_paths=set(),
        _state_cache={},
        settings=SimpleNamespace(ingest_directory=str(tmp_path)),
        state=SimpleNamespace(jobs=manager,dataset=SimpleNamespace(
            availability_for_path=lambda _path:"outside_library",
        )),state_progress=QProgressBar(),
        count=QLabel(),_compute_state=compute,render_page=Mock(),
    )
    for name in (
        "_start_state_scan","_queue_missing_state_scan","_state_scan_complete",
        "_state_scan_cancelled","_state_scan_failed",
    ):
        setattr(page,name,MethodType(getattr(IngestPage,name),page))

    page._start_state_scan([image]); assert started.wait(1)
    first_job=manager.get(page._state_scan_task.job_id)
    assert "Checking Image Knowledge readiness" in page.state_progress.format()
    assert "does not run AI" in page.state_progress.toolTip()
    page._queue_missing_state_scan([image,untouched])

    assert not first_job.cancel_requested
    assert page._state_scan_missing_paths=={untouched}
    release.set()
    assert _wait_for_qt(
        app,lambda:page._state_scan_task is None
        and page._state_cache.get(image)=="stale"
        and page._state_cache.get(untouched)=="current",
    )
    assert calls==[image,untouched]
    assert page.render_page.call_count==2
    assert manager.active()==[]


def test_ingest_state_scan_cancel_drops_queued_discovery(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication,QLabel,QProgressBar
    from qt_app.ingest_page import IngestPage

    app=QApplication.instance() or QApplication([])
    image=tmp_path/"incoming.png"; image.write_bytes(b"synthetic")
    untouched=tmp_path/"untouched.png"; untouched.write_bytes(b"synthetic")
    manager=BackgroundJobManager(limits={"io":1})
    started=threading.Event(); release=threading.Event(); calls=[]
    def compute(path):
        calls.append(path);started.set();assert release.wait(2);return "current"
    page=SimpleNamespace(
        images=[image,untouched],_state_scan_generation=0,_state_scan_task=None,
        _state_scan_restart_requested=False,_state_scan_missing_paths=set(),
        _state_cache={},settings=SimpleNamespace(ingest_directory=str(tmp_path)),
        state=SimpleNamespace(jobs=manager,dataset=SimpleNamespace(
            availability_for_path=lambda _path:"outside_library",
        )),state_progress=QProgressBar(),count=QLabel(),
        _compute_state=compute,render_page=Mock(),
    )
    for name in (
        "_start_state_scan","_queue_missing_state_scan","_state_scan_complete",
        "_state_scan_cancelled","_state_scan_failed",
    ):
        setattr(page,name,MethodType(getattr(IngestPage,name),page))

    page._start_state_scan([image]); assert started.wait(1)
    page._queue_missing_state_scan([untouched])
    first_job=manager.get(page._state_scan_task.job_id)
    manager.cancel(first_job.id);release.set()
    assert _wait_for_qt(
        app,lambda:page._state_scan_task is None and manager.active()==[],
    )
    app.processEvents();time.sleep(.05);app.processEvents()
    assert calls==[image]
    assert page._state_scan_missing_paths==set()
    assert untouched not in page._state_cache


def test_ingest_shutdown_drains_state_scan_before_disposing_widgets(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication,QLabel,QProgressBar
    from qt_app import ingest_page as ingest_module
    from qt_app.ingest_page import IngestPage

    app=QApplication.instance() or QApplication([])
    image=tmp_path/"incoming.png"; image.write_bytes(b"synthetic")
    later=tmp_path/"later.png"; later.write_bytes(b"synthetic")
    manager=BackgroundJobManager(limits={"io":1})
    started=threading.Event(); release=threading.Event()
    rendered=Mock(); finished=Mock()
    def compute(_path):
        started.set(); assert release.wait(3)
        return "must not publish after shutdown"
    page=SimpleNamespace(
        images=[image,later],_state_scan_generation=0,_state_scan_task=None,
        _state_scan_restart_requested=False,_state_scan_missing_paths=set(),
        _state_cache={},_shutdown_requested=False,_batch_task=None,
        settings=SimpleNamespace(ingest_directory=str(tmp_path)),
        state=SimpleNamespace(jobs=manager,dataset=SimpleNamespace(
            availability_for_path=lambda _path:"outside_library",
        )),state_progress=QProgressBar(),count=QLabel(),
        _compute_state=compute,render_page=rendered,
        _notify_background_work_finished=finished,
    )
    monkeypatch.setattr(ingest_module,"history_dialogs_busy",lambda _page:False)
    monkeypatch.setattr(ingest_module,"close_history_dialogs",lambda _page:False)
    for name in (
        "_start_state_scan","_queue_missing_state_scan","_finish_state_scan_shutdown",
        "_state_scan_complete","_state_scan_cancelled","_state_scan_failed",
    ):
        setattr(page,name,MethodType(getattr(IngestPage,name),page))
    try:
        page._start_state_scan([image]); assert started.wait(1)
        page._queue_missing_state_scan([later])
        task=page._state_scan_task
        assert IngestPage.has_active_background_work(page)
        assert IngestPage.request_background_shutdown(page)
        assert page._state_scan_task is task
        assert manager.get(task.job_id).cancel_requested
        page._queue_missing_state_scan([later])
        page._start_state_scan([later])
        assert page._state_scan_task is task
        assert page._state_scan_missing_paths==set()
        assert page._state_scan_restart_paths==set()
        release.set()
        assert _wait_for_qt(app,lambda:page._state_scan_task is None and finished.called)
        assert not IngestPage.has_active_background_work(page)
        assert page._state_cache=={}
        rendered.assert_not_called()
        assert page._state_scan_paths==()
    finally:
        release.set()
        manager.shutdown(wait=True)
        page.state_progress.close();page.count.close()


def test_ingest_missing_state_discovery_skips_validated_cancelled_library(tmp_path):
    from qt_app.ingest_page import IngestPage

    cancelled=tmp_path/"cancelled.png"
    incoming=tmp_path/"incoming.png"
    scan=Mock()
    page=SimpleNamespace(
        images=[cancelled,incoming],_state_cache={},_state_scan_task=None,
        state=SimpleNamespace(dataset=SimpleNamespace(
            availability_for_path=lambda path:(
                "validated_cancelled" if path==cancelled else "outside_library"
            ),
        )),_start_state_scan=scan,
    )

    IngestPage._queue_missing_state_scan(page,[cancelled,incoming])

    scan.assert_called_once_with([incoming])


def test_managed_ingest_returns_states_from_records_it_already_loaded(
    monkeypatch,tmp_path,
):
    from qt_app.ingest_page import IngestPage

    image=tmp_path/"incoming.png"
    loaded_record=SimpleNamespace(image_path=image)
    initialized=SimpleNamespace(
        created=0,refreshed=0,reused=1,failed=0,cancelled=False,
        history_interrupted=False,issues=[],
    )
    automatic=SimpleNamespace(
        processed=0,skipped=0,cancelled=False,errors=[],changed_paths=[],
    )

    class Initializer:
        def __init__(self,**_kwargs):pass

        def initialize_many(
            self,paths,*,progress,should_cancel,on_cache_complete,
            history_operation_factory=None,
        ):
            on_cache_complete(paths[0],loaded_record,{})
            return initialized

    class Automatic:
        def __init__(self,*_args,**_kwargs):pass

        def analyze_many(self,*_args,**_kwargs):return automatic

    monkeypatch.setattr(
        "qt_app.ingest_page.ImageAuthorityInitializationService",Initializer,
    )
    monkeypatch.setattr(
        "qt_app.ingest_page.AutomaticAIAnalysisService",Automatic,
    )
    captured={}
    def run_batch(operation,_label,paths,**_kwargs):
        captured.update(operation(paths,lambda *_args:None,lambda:False))
        return True
    page=SimpleNamespace(
        settings=SimpleNamespace(
            auto_import_source_evidence=False,
            ingest_directory=str(tmp_path),
        ),
        state=SimpleNamespace(
            knowledge=Mock(),ai=Mock(),ai_work_lease=None,
        ),
        images=[image],_run_batch=run_batch,
        _compute_state_from_record=Mock(return_value="cached state"),
    )

    IngestPage._start_managed_ingest(page,automatic=True)

    assert captured["workflow_states"]=={image:"cached state"}
    assert captured["skip_followup_state_scan"] is True
    page._compute_state_from_record.assert_called_once_with(
        loaded_record,derived_result={},
    )


def test_managed_ingest_skips_unchanged_persisted_images(monkeypatch,tmp_path):
    from qt_app.ingest_page import IngestPage

    image=tmp_path/"remembered.png"
    cached=((None,None),("reviewed","green","Ready","Complete"),("",""),"complete")
    initialized=SimpleNamespace(
        created=0,refreshed=0,reused=1,failed=0,issues=[],cancelled=False,
        history_interrupted=False,
    )
    automatic=SimpleNamespace(
        processed=0,skipped=0,errors=[],changed_paths=[],cancelled=False,
    )
    captured={}

    class Initializer:
        def __init__(self,**kwargs):
            captured["trusted"]=set(kwargs.get("trusted_existing",()))

        def initialize_many(self,*_args,**_kwargs):
            return initialized

    class Automatic:
        def __init__(self,*_args,**_kwargs):pass

        def analyze_many(self,paths,**_kwargs):
            captured["automatic_paths"]=list(paths)
            return automatic

    monkeypatch.setattr(
        "qt_app.ingest_page.ImageAuthorityInitializationService",Initializer,
    )
    monkeypatch.setattr(
        "qt_app.ingest_page.AutomaticAIAnalysisService",Automatic,
    )
    result={}
    page=SimpleNamespace(
        settings=SimpleNamespace(
            auto_import_source_evidence=False,ingest_directory=str(tmp_path),
        ),
        state=SimpleNamespace(knowledge=Mock(),ai=Mock(),ai_work_lease=None),
        images=[image],_workflow_index=None,
        _readiness_context_fingerprint="context-a",
        _trusted_workflow_paths={image},_state_cache={image:cached},
        workflow_states=Mock(),
        _run_batch=lambda operation,_label,paths,**_kwargs:result.update(
            operation(paths,lambda *_args:None,lambda:False)
        ),
    )

    IngestPage._start_managed_ingest(page,automatic=True)

    assert captured=={"trusted":{image},"automatic_paths":[]}
    assert result["workflow_states"]=={image:cached}


def test_ingest_cached_gallery_state_never_reprobes_filesystem(monkeypatch,tmp_path):
    from qt_app.ingest_page import IngestPage

    images=[tmp_path/f"{index:05d}.png" for index in range(10_000)]
    cached=(
        (None,None),
        ("reviewed","green","Ready","Image Knowledge complete"),
        ("", ""),
    )
    page=SimpleNamespace(
        images=images,
        _state_cache={path:cached for path in images},
        _attention_report=SimpleNamespace(items=(),image_paths=()),
        _attention_items_for_path=lambda _path:(),
        state_filter=SimpleNamespace(currentData=lambda:"all"),
        _state_signatures=Mock(
            side_effect=AssertionError("gallery sorting probed the filesystem")
        ),
    )
    page._state_for=MethodType(IngestPage._state_for,page)
    page._stage_for=MethodType(IngestPage._stage_for,page)
    monkeypatch.setattr(
        "qt_app.ingest_page.filter_content_paths",
        lambda paths:(list(paths),0),
    )

    available,hidden,total=IngestPage._available_paths(page)

    assert available==images
    assert hidden==0 and total==10_000
    page._state_signatures.assert_not_called()


def test_ingest_uncached_checking_state_does_not_probe_filesystem(tmp_path):
    from qt_app.ingest_page import IngestPage

    image=tmp_path/"unclassified.png"
    page=SimpleNamespace(
        _state_cache={},
        _attention_items_for_path=lambda _path:(),
        _state_signatures=Mock(
            side_effect=AssertionError("uncached state probed the filesystem")
        ),
    )

    state=IngestPage._state_for(page,image)

    assert state[0]=="review"
    assert "Checking" in state[2]
    page._state_signatures.assert_not_called()


def test_partial_stage_detail_filter_classifies_only_known_records(tmp_path):
    from qt_app.ingest_page import IngestPage

    unprepared=tmp_path/"unprepared.png"
    partial=tmp_path/"partial.png"
    ready=tmp_path/"ready.png"
    scan=Mock()
    page=SimpleNamespace(
        page=3,images=[unprepared,partial,ready],_state_cache={},
        _known_record_paths={partial,ready},
        state_filter=SimpleNamespace(currentData=lambda:"ai"),
        _sync_state_filter_emphasis=Mock(),_start_state_scan=scan,
        render_page=Mock(),
    )

    IngestPage.filter_state_changed(page)

    scan.assert_called_once_with([partial,ready])
    assert page.page==0
    page.render_page.assert_called_once_with()


def test_ingest_loaded_record_state_reuses_initializer_freshness(tmp_path):
    from qt_app.ingest_page import IngestPage

    record=SimpleNamespace(image_path=tmp_path/"incoming.png")
    workflow=SimpleNamespace(
        key="reviewed",color="green",detail="Ready",
        label="Image Knowledge complete",last_sdxl_ai_scan="",
        last_plain_language_ai_scan="",
    )
    page=SimpleNamespace(
        workflow_states=SimpleNamespace(
            assess_record=Mock(return_value=workflow),
        ),
        _state_signatures=Mock(
            side_effect=AssertionError("initializer freshness was re-probed")
        ),
        _state_cache_value=IngestPage._state_cache_value,
    )

    cached=IngestPage._compute_state_from_record(
        page,record,derived_result={"current":"rules"},
    )

    assert cached[0]==(None,None)
    assert cached[1][0]=="reviewed"
    page._state_signatures.assert_not_called()
    page.workflow_states.assess_record.assert_called_once_with(
        record,include_output_health=False,
        derived_result={"current":"rules"},
    )


@pytest.mark.parametrize("automatic",[False,True])
def test_ingest_scan_keeps_manual_recheck_read_only(tmp_path,automatic):
    from qt_app.ingest_page import IngestPage

    image=tmp_path/"incoming.png"
    page=SimpleNamespace(
        _scan_task=object(),refresh_button=Mock(),state_progress=Mock(),
        images=[],selected=set(),
        page=3,_state_cache={image:"stale"},
        state=SimpleNamespace(
            moves=SimpleNamespace(last_available=lambda:None),
        ),
        render_page=Mock(),_start_state_scan=Mock(),
        _start_managed_ingest=Mock(),_set_attention_report=Mock(),
    )

    IngestPage._scan_complete(page,tmp_path,[image],automatic=automatic)

    assert page.images==[image] and page.page==0 and page._state_cache=={}
    if automatic:
        page._start_managed_ingest.assert_called_once_with(automatic=True)
        page._start_state_scan.assert_not_called()
    else:
        page._start_managed_ingest.assert_not_called()
        page._start_state_scan.assert_called_once_with([image])


def test_ordinary_ingest_open_does_not_classify_the_whole_folder(tmp_path):
    from qt_app.ingest_page import IngestPage

    images=[tmp_path/f"incoming-{index}.png" for index in range(50)]
    page=SimpleNamespace(
        _scan_task=object(),refresh_button=Mock(),state_progress=Mock(),
        images=[],selected=set(),page=0,_state_cache={},
        state=SimpleNamespace(moves=SimpleNamespace(last_available=lambda:None)),
        render_page=Mock(),_start_state_scan=Mock(),
        _start_managed_ingest=Mock(),_set_attention_report=Mock(),
    )

    IngestPage._scan_complete(
        page,tmp_path,images,automatic=False,full_readiness=False,
    )

    page._start_state_scan.assert_not_called()
    assert page.images==images


def test_missing_ingest_record_uses_inventory_signatures_without_record_load(tmp_path):
    from qt_app.ingest_page import IngestPage

    image=tmp_path/"incoming.png"
    page=SimpleNamespace(
        _state_signatures=Mock(return_value=(None,None)),
        workflow_states=SimpleNamespace(
            assess=Mock(side_effect=AssertionError("missing record was reopened")),
        ),
    )

    cached=IngestPage._compute_state(page,image)

    assert cached[0]==(None,None)
    assert cached[1][0]=="incomplete"
    assert cached[1][2]=="No prepared image data"
    page.workflow_states.assess.assert_not_called()
