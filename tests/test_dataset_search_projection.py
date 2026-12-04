from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from core.dataset_search_projection import (
    DatasetSearchProjectionStore,DatasetSearchSpec,normalize_dataset_query,
)
from core.ingest_gallery_projection import RevisionDict
from qt_app.dataset_page import DatasetPage


def test_no_library_does_not_offer_search_retry_as_next_action():
    page=SimpleNamespace(
        dataset=SimpleNamespace(roots=()),
        _dataset_search_accepted_spec=None,
        _dataset_search_task=None,
        _filter_state_task=None,
        _deferred_dataset_filter=None,
    )
    assert DatasetPage._dataset_search_pending_text(page)==""
    assert not DatasetPage._dataset_search_retry_available(page)
    assert DatasetPage._dataset_search_results_ready(page) is True

    page.dataset=SimpleNamespace(roots=(Path("synthetic-library"),))
    assert "retry" in DatasetPage._dataset_search_pending_text(page)
    assert DatasetPage._dataset_search_retry_available(page)


def _dataset(paths, records):
    index=SimpleNamespace(_records_revision=0,records_by_path=Mock(return_value=records))
    return SimpleNamespace(images=paths,index=index),index


def _record(*,tags=(),descriptions=(),sidecar=True):
    return SimpleNamespace(
        tags=list(tags),plain_language=list(descriptions),sidecar_exists=sidecar,
    )


def test_normalized_typed_catalog_reuses_rows_for_repeated_typeahead(tmp_path):
    paths=[tmp_path/f"{number:05}.png" for number in range(10_000)]
    records={
        path:_record(
            tags=("solo",),
            descriptions=("A unique blue bicycle." if number==9_999 else "A person outdoors.",),
        )
        for number,path in enumerate(paths)
    }
    dataset,index=_dataset(paths,records)
    store=DatasetSearchProjectionStore()

    first=store.project(
        dataset,DatasetSearchSpec(query="unique blue"),readiness_cache={},
    )
    second=store.project(
        dataset,DatasetSearchSpec(query="bicycle"),readiness_cache={},
    )

    assert first.paths==(paths[-1],)
    assert second.paths==(paths[-1],)
    assert index.records_by_path.call_count==1


def test_query_preserves_existing_casefolded_substring_behavior(tmp_path):
    path=tmp_path/"image.png"
    dataset,_index=_dataset(
        [path],{path:_record(descriptions=("A blue bicycle.",))},
    )
    store=DatasetSearchProjectionStore()

    assert normalize_dataset_query(" Blue Bicycle ")=="blue bicycle"
    assert normalize_dataset_query("blue  bicycle")=="blue  bicycle"
    assert store.project(
        dataset,DatasetSearchSpec(query="blue bicycle"),readiness_cache={},
    ).paths==(path,)
    assert store.project(
        dataset,DatasetSearchSpec(query="blue  bicycle"),readiness_cache={},
    ).paths==()


def test_source_revision_rebuilds_normalized_rows_and_retains_selected_paths(tmp_path):
    first=tmp_path/"first.png"; second=tmp_path/"second.png"
    records={first:_record(tags=("first",)),second:_record(tags=("second",))}
    dataset,index=_dataset([first,second],records)
    store=DatasetSearchProjectionStore()

    before=store.project(
        dataset,DatasetSearchSpec(query="first"),readiness_cache={},
        selected_paths={str(first),str(second)},
    )
    records[first]=_record(tags=("updated",))
    index._records_revision=1
    after=store.project(
        dataset,DatasetSearchSpec(query="updated"),readiness_cache={},
        selected_paths={str(first),str(second)},
    )

    assert before.paths==(first,)
    assert before.retained_selected==(str(first),)
    assert after.paths==(first,)
    assert after.retained_selected==(str(first),)
    assert index.records_by_path.call_count==2


def test_cancellation_checks_the_large_catalog_before_publishing(tmp_path):
    paths=[tmp_path/f"{number:05}.png" for number in range(512)]
    dataset,_index=_dataset(paths,{path:_record(tags=("solo",)) for path in paths})
    store=DatasetSearchProjectionStore()
    checks=iter((True,False))

    with pytest.raises(InterruptedError):
        store.project(
            dataset,DatasetSearchSpec(query="solo"),readiness_cache={},
            should_continue=lambda:next(checks),
        )


def test_new_query_blocks_matching_actions_until_its_projection_is_accepted():
    control=SimpleNamespace(currentData=lambda:"all")
    header=SimpleNamespace(set_status=Mock())
    page=SimpleNamespace(
        _dataset_search_task=None,
        _dataset_search_accepted_spec=DatasetSearchSpec(query="old query"),
        state_filter=control,record_filter=control,
        projection_filter=control,caption_filter=control,
        search=SimpleNamespace(text=lambda:"new query"),header=header,
    )

    assert not DatasetPage._dataset_search_results_ready(page)
    assert "needs a retry" in header.set_status.call_args.args[0]


def test_revision_change_during_matching_cannot_label_old_rows_current(tmp_path,monkeypatch):
    path=tmp_path/"image.png"
    dataset,index=_dataset([path],{path:_record(tags=("old",))})
    store=DatasetSearchProjectionStore()
    original=store._matches
    def change_during_match(*args):
        index._records_revision+=1
        return original(*args)
    monkeypatch.setattr(store,"_matches",change_during_match)
    with pytest.raises(InterruptedError,match="source changed"):
        store.project(dataset,DatasetSearchSpec(query="old"),readiness_cache={})


def test_single_library_readability_is_not_assumed(tmp_path):
    path=tmp_path/"offline.png"
    dataset,_index=_dataset([path],{path:_record(tags=("solo",))})
    dataset.storage_availability=lambda _path:SimpleNamespace(readable=False)
    result=DatasetSearchProjectionStore().project(
        dataset,DatasetSearchSpec(stage_mode="complete"),
        readiness_cache={path:(None,SimpleNamespace(ready=True))},
    )
    assert result.paths==() and result.stale_paths==()


def test_paused_library_projection_shows_known_rows_without_restarting_checks(tmp_path):
    known=tmp_path/"known.png"; pending=tmp_path/"pending.png"
    dataset,_index=_dataset([known,pending],{p:_record() for p in (known,pending)})
    dataset.storage_availability=lambda _path:SimpleNamespace(readable=True)
    dataset.availability_for_path=lambda _path:"validated_cancelled"
    projection=DatasetSearchProjectionStore().project(
        dataset,DatasetSearchSpec(stage_mode="complete"),
        readiness_cache={known:(None,SimpleNamespace(ready=True))},
    )
    assert projection.paths==(known,)
    assert projection.stale_paths==() and projection.paused_count==1
    page=SimpleNamespace(
        dataset=dataset,header=SimpleNamespace(set_status=Mock()),
        batch_selected=set(),render_page=Mock(),
        _start_workflow_filter_scan=Mock(),
    )
    DatasetPage._apply_dataset_search_projection(
        page,projection,spec=DatasetSearchSpec(stage_mode="complete"),requested_page=0,
    )
    assert page.filtered==(known,)
    page._start_workflow_filter_scan.assert_not_called()
    assert "paused" in page.header.set_status.call_args.args[0]


class _Signal:
    def __init__(self):self.callbacks=[]
    def connect(self,callback):self.callbacks.append(callback)
    def emit(self,*args):
        for callback in self.callbacks:callback(*args)


def _async_page(tmp_path,monkeypatch,count=10_000):
    from qt_app import dataset_page as module
    from types import MethodType
    paths=[tmp_path/f"{number:05}.png" for number in range(count)]
    dataset,index=_dataset(paths,{path:_record(tags=("solo",)) for path in paths})
    dataset.root=tmp_path
    tasks=[]
    class HoldingTask:
        def __init__(self,manager,name,callable_,**kwargs):
            self.callable=callable_; self.key=kwargs["key"]; self.cancelled=False
            self.signals=SimpleNamespace(complete=_Signal(),failed=_Signal(),cancelled=_Signal())
        def start(self):tasks.append(self)
        def cancel(self):self.cancelled=True
        def result(self):return self.callable(SimpleNamespace(checkpoint=lambda:True))
    monkeypatch.setattr(module,"CoordinatedCallTask",HoldingTask)
    controls=SimpleNamespace(currentData=lambda:"all")
    query=SimpleNamespace(value="solo")
    page=SimpleNamespace(
        dataset=dataset,state=SimpleNamespace(jobs=object()),
        state_filter=controls,record_filter=controls,projection_filter=controls,
        caption_filter=controls,search=SimpleNamespace(text=lambda:query.value),
        batch_mode="",batch_selected=set(),page=0,filtered=(Path("prior.png"),),
        _readiness_cache={},_dataset_search_store=DatasetSearchProjectionStore(),
        _dataset_search_accepted_spec=None,header=SimpleNamespace(set_status=Mock()),
        render_page=Mock(),_notify_background_work_finished=Mock(),
        _start_workflow_filter_scan=Mock(),
    )
    page.apply_filters=MethodType(DatasetPage.apply_filters,page)
    return page,index,query,tasks


def test_ten_thousand_row_typeahead_returns_before_index_work_and_reuses_projection(tmp_path,monkeypatch):
    from time import perf_counter
    page,index,query,tasks=_async_page(tmp_path,monkeypatch)
    times=[]
    for text in ("s","so","sol","solo"):
        query.value=text
        started=perf_counter(); page.apply_filters(); times.append(perf_counter()-started)
    assert max(times)<0.250
    index.records_by_path.assert_not_called()
    assert all(task.cancelled for task in tasks[:-1])
    last=tasks[-1]
    last.signals.complete.emit(last.result())
    assert len(page.filtered)==10_000
    assert DatasetPage._dataset_search_results_ready(page)
    page.header.set_status.assert_called_with("")
    catalog=page._dataset_search_store._catalog
    query.value="00009"
    page.apply_filters()
    tasks[-1].signals.complete.emit(tasks[-1].result())
    assert page.filtered==(page.dataset.images[9],)
    assert page._dataset_search_store._catalog is catalog
    assert index.records_by_path.call_count==1


def test_revisited_filter_reuses_exact_projection_before_readiness_copy(tmp_path,monkeypatch):
    class CountingReadiness(RevisionDict):
        def __init__(self,*args,**kwargs):
            super().__init__(*args,**kwargs); self.items_calls=0
        def items(self):
            self.items_calls+=1
            return super().items()

    page,index,query,tasks=_async_page(tmp_path,monkeypatch)
    page._readiness_cache=CountingReadiness(
        {path:(None,SimpleNamespace(ready=True)) for path in page.dataset.images}
    )
    matches=page._dataset_search_store._matches
    visits=0
    def counted_matches(*args):
        nonlocal visits
        visits+=1
        return matches(*args)
    monkeypatch.setattr(page._dataset_search_store,"_matches",counted_matches)

    for value in ("solo","missing","solo"):
        query.value=value
        page.apply_filters()
        tasks[-1].signals.complete.emit(tasks[-1].result())

    assert len(tasks)==3
    assert visits==20_000
    assert page._readiness_cache.items_calls==2
    assert index.records_by_path.call_count==1
    assert len(page.filtered)==10_000


def test_large_selection_reaches_worker_as_immutable_constant_lookup_set(tmp_path,monkeypatch):
    page,_index,_query,tasks=_async_page(tmp_path,monkeypatch)
    page.batch_selected={str(path) for path in page.dataset.images}
    captured=[]
    project=page._dataset_search_store.project
    def inspect_selection(*args,**kwargs):
        captured.append(kwargs["selected_paths"])
        return project(*args,**kwargs)
    monkeypatch.setattr(page._dataset_search_store,"project",inspect_selection)

    page.apply_filters()
    tasks[-1].signals.complete.emit(tasks[-1].result())

    assert len(captured)==1
    assert isinstance(captured[0],frozenset)
    assert len(captured[0])==10_000
    assert page.batch_selected==set(captured[0])


def _prime_cached_projection(store,dataset,spec,readiness,*,source_generation=0):
    cached,context=store.cached_projection(
        dataset,spec,readiness_owner=readiness,
        source_generation=source_generation,
    )
    assert cached is None and context is not None
    return store.project(
        dataset,spec,readiness_cache=dict(readiness.items()),
        cache_context=context,cache_guard=lambda:True,
    )


def test_projection_cache_misses_changed_source_readiness_owner_and_generation(tmp_path):
    path=tmp_path/"image.png"
    dataset,index=_dataset([path],{path:_record(tags=("solo",))})
    store=DatasetSearchProjectionStore(); spec=DatasetSearchSpec(query="solo")
    readiness=RevisionDict({path:(None,SimpleNamespace(ready=True))})
    projection=_prime_cached_projection(store,dataset,spec,readiness)
    assert store.cached_projection(
        dataset,spec,readiness_owner=readiness,source_generation=0,
    )[0] is projection

    index._records_revision+=1
    assert store.cached_projection(
        dataset,spec,readiness_owner=readiness,source_generation=0,
    )[0] is None
    index._records_revision-=1
    readiness[path]=(None,SimpleNamespace(ready=False))
    assert store.cached_projection(
        dataset,spec,readiness_owner=readiness,source_generation=0,
    )[0] is None
    replacement=RevisionDict(readiness)
    replacement.revision=readiness.revision
    assert store.cached_projection(
        dataset,spec,readiness_owner=replacement,source_generation=0,
    )[0] is None
    assert store.cached_projection(
        dataset,spec,readiness_owner=readiness,source_generation=1,
    )[0] is None


def test_projection_cache_is_bounded_and_never_bypasses_cancellation(tmp_path):
    path=tmp_path/"image.png"
    dataset,_index=_dataset([path],{path:_record(tags=("solo",))})
    store=DatasetSearchProjectionStore(); readiness=RevisionDict()
    specs=[DatasetSearchSpec(query=f"query-{number}") for number in range(9)]
    for spec in specs:
        _prime_cached_projection(store,dataset,spec,readiness)
    assert len(store._projection_results)==8
    assert store.cached_projection(
        dataset,specs[0],readiness_owner=readiness,source_generation=0,
    )[0] is None
    with pytest.raises(InterruptedError,match="cancelled"):
        store.cached_projection(
            dataset,specs[-1],readiness_owner=readiness,
            source_generation=0,should_continue=lambda:False,
        )


def test_projection_cache_requires_revisioned_unselected_scope(tmp_path):
    path=tmp_path/"image.png"
    dataset,_index=_dataset([path],{path:_record(tags=("solo",))})
    store=DatasetSearchProjectionStore(); spec=DatasetSearchSpec(query="solo")
    assert store.cached_projection(
        dataset,spec,readiness_owner={},source_generation=0,
    )==(None,None)
    assert store.cached_projection(
        dataset,spec,readiness_owner=RevisionDict(),source_generation=0,
        selected_paths=(str(path),),
    )==(None,None)


@pytest.mark.parametrize("drift",["query","index","inventory","availability","scope","selection","shutdown"])
def test_late_async_projection_refuses_every_changed_input(tmp_path,monkeypatch,drift):
    page,index,query,tasks=_async_page(tmp_path,monkeypatch,count=2)
    page.apply_filters(); task=tasks[-1]; result=task.result()
    previous=page.filtered
    if drift=="query":query.value="different"
    elif drift=="index":index._records_revision+=1
    elif drift=="inventory":page.dataset.images=[tmp_path/"replacement.png",page.dataset.images[1]]
    elif drift=="availability":page.dataset.storage_states={page.dataset.images[0]:object()}
    elif drift=="scope":page._dataset_scope_generation=1
    elif drift=="selection":page._dataset_search_selection_generation=1
    elif drift=="shutdown":page._shutdown_requested=True
    task.signals.complete.emit(result)
    assert page.filtered is previous
    if drift=="shutdown":page.render_page.assert_not_called()
    else:page.render_page.assert_called_once_with()
    assert not DatasetPage._dataset_search_results_ready(page)


def test_failed_same_spec_refresh_does_not_reauthorize_old_matching_scope(tmp_path,monkeypatch):
    page,_index,_query,tasks=_async_page(tmp_path,monkeypatch,count=2)
    page.apply_filters(); tasks[-1].signals.complete.emit(tasks[-1].result())
    assert DatasetPage._dataset_search_results_ready(page)
    page.apply_filters(); tasks[-1].signals.failed.emit("synthetic failure")
    assert len(page.filtered)==2
    assert not DatasetPage._dataset_search_results_ready(page)


def test_selection_drift_uses_new_job_and_ignores_old_completion(tmp_path,monkeypatch):
    page,_index,_query,tasks=_async_page(tmp_path,monkeypatch,count=2)
    page.apply_filters(); old=tasks[-1]; old_result=old.result()
    page.batch_selected={str(page.dataset.images[0])}
    DatasetPage._dataset_search_selection_changed(page)
    new=tasks[-1]
    assert old.cancelled and old.key!=new.key
    old.signals.complete.emit(old_result)
    assert page.filtered==(Path("prior.png"),)
    new.signals.complete.emit(new.result())
    assert page.batch_selected=={str(page.dataset.images[0])}


def test_shutdown_detaches_search_that_will_emit_no_completion(tmp_path,monkeypatch):
    page,_index,_query,tasks=_async_page(tmp_path,monkeypatch,count=2)
    page.apply_filters(); task=tasks[-1]; result=task.result()
    DatasetPage.request_background_shutdown(page)
    assert task.cancelled and page._dataset_search_task is None
    task.signals.complete.emit(result)
    assert page.filtered==(Path("prior.png"),)


def test_automatic_readiness_refresh_rebuilds_accepted_search(tmp_path,monkeypatch):
    page,_index,_query,_tasks=_async_page(tmp_path,monkeypatch,count=2)
    task=object()
    page._filter_state_task=task; page._filter_state_automatic=True
    page._filter_generation=7; page.cancel_projection_button=Mock()
    page.state.finish_long_operation=Mock(); page.cards={}
    page.apply_filters=Mock()
    DatasetPage._workflow_filter_complete(page,task,(7,{},False))
    page.apply_filters.assert_called_once_with(preserve_page=True)


def test_startup_busy_filter_retains_retry_without_modal_or_repeated_search(tmp_path,monkeypatch):
    from types import MethodType
    from qt_app import dataset_page as module

    page,index,query,tasks=_async_page(tmp_path,monkeypatch,count=2)
    page.stage_tabs=SimpleNamespace(currentIndex=lambda:0,tabData=lambda _:"complete")
    page._filter_state_task=None
    page._dataset_filter_retry_timer=Mock()
    page.state.begin_long_operation=Mock(return_value=(False,"Opening remembered libraries"))
    page.state.jobs=SimpleNamespace(active=Mock(return_value=[object()]))
    page._start_workflow_filter_scan=MethodType(DatasetPage._start_workflow_filter_scan,page)
    modal=Mock()
    monkeypatch.setattr(module,"show_operation_in_progress",modal)
    page.apply_filters()
    tasks[-1].signals.complete.emit(tasks[-1].result())

    modal.assert_not_called()
    assert "after Opening remembered libraries finishes" in page.header.set_status.call_args.args[0]
    assert page._deferred_dataset_filter is not None
    assert not DatasetPage._dataset_search_results_ready(page)
    for _ in range(3):
        DatasetPage._retry_dataset_filter(page)
    assert len(tasks)==1
    assert index.records_by_path.call_count==1
    page.state.begin_long_operation.assert_called_once()

    page.state.jobs.active.return_value=[]
    page._start_workflow_filter_scan=Mock(return_value=True)
    DatasetPage._retry_dataset_filter(page)
    page._start_workflow_filter_scan.assert_called_once_with(
        tuple(page.dataset.images),defer_if_busy=True,
    )
    assert page._deferred_dataset_filter is None


@pytest.mark.parametrize("outcome",["failed","cancelled"])
def test_empty_search_terminal_state_replaces_searching_copy(tmp_path,monkeypatch,outcome):
    page,_index,_query,tasks=_async_page(tmp_path,monkeypatch,count=2)
    page.filtered=()
    page.batch_selected={str(page.dataset.images[0])}
    page.retry_search_button=Mock()
    page.apply_filters()
    requested=page._dataset_search_requested_spec
    assert "Searching images" in DatasetPage._dataset_search_pending_text(page)
    page.render_page.reset_mock()
    if outcome=="failed":tasks[-1].signals.failed.emit("Synthetic failure")
    else:tasks[-1].signals.cancelled.emit()
    assert "retry" in DatasetPage._dataset_search_pending_text(page)
    page.render_page.assert_called_once_with()
    page.retry_search_button.setVisible.assert_called_with(True)
    page.page=3
    page.apply_filters(preserve_page=True)
    assert len(tasks)==2
    assert page._dataset_search_requested_spec==requested
    assert page.page==3
    assert page.batch_selected=={str(page.dataset.images[0])}
    page.retry_search_button.setVisible.assert_called_with(False)
    assert tasks[-1].key!=tasks[0].key


@pytest.mark.parametrize("outcome",["failed","cancelled"])
def test_filter_terminal_state_drops_deferred_retry(tmp_path,monkeypatch,outcome):
    from qt_app import dataset_page as module
    page,_index,_query,_tasks=_async_page(tmp_path,monkeypatch,count=2)
    page.filtered=()
    page._dataset_filter_retry_timer=Mock()
    page._deferred_dataset_filter=object()
    page._filter_state_task=object(); page._filter_generation=1
    page._filter_state_automatic=False; page.cancel_projection_button=Mock()
    page.state.finish_long_operation=Mock()
    monkeypatch.setattr(module.QMessageBox,"warning",Mock())
    task=page._filter_state_task
    if outcome=="failed":DatasetPage._workflow_filter_failed(page,task,"Synthetic failure")
    else:DatasetPage._workflow_filter_complete(page,task,(1,{},True))
    assert page._deferred_dataset_filter is None
    assert page._filter_state_task is None
    assert "retry" in DatasetPage._dataset_search_pending_text(page)
    page.render_page.assert_called_once_with()


@pytest.mark.parametrize("drift",["query","index","inventory","availability","scope","selection","shutdown"])
def test_deferred_filter_rechecks_inputs_before_reading_status(tmp_path,monkeypatch,drift):
    page,index,query,tasks=_async_page(tmp_path,monkeypatch,count=2)
    page.stage_tabs=SimpleNamespace(currentIndex=lambda:0,tabData=lambda _:"complete")
    page._filter_state_task=None
    page._dataset_filter_retry_timer=Mock()
    page._start_workflow_filter_scan=Mock(return_value=False)
    page.apply_filters(); tasks[-1].signals.complete.emit(tasks[-1].result())
    page._start_workflow_filter_scan.reset_mock()
    page.state.jobs=SimpleNamespace(active=lambda:[])
    page.apply_filters=Mock()
    if drift=="query":query.value="different"
    elif drift=="index":index._records_revision+=1
    elif drift=="inventory":page.dataset.images=list(reversed(page.dataset.images))
    elif drift=="availability":page.dataset.storage_states={page.dataset.images[0]:object()}
    elif drift=="scope":page._dataset_scope_generation=1
    elif drift=="selection":page._dataset_search_selection_generation=1
    elif drift=="shutdown":DatasetPage.request_background_shutdown(page)

    DatasetPage._retry_dataset_filter(page)

    page._start_workflow_filter_scan.assert_not_called()
    assert page._deferred_dataset_filter is None
    if drift=="shutdown":page.apply_filters.assert_not_called()
    else:page.apply_filters.assert_called_once_with(preserve_page=True)


@pytest.mark.parametrize("outcome",["complete","cancelled","failed"])
def test_real_dataset_resumes_default_complete_filter_after_startup(tmp_path,monkeypatch,outcome):
    import json
    from time import perf_counter,sleep
    from PySide6.QtGui import QImage,QColor,QFontDatabase
    from PySide6.QtWidgets import QApplication
    from core import AppSettings,AppState,ImageWorkflowState,TagDatabase
    from core.dataset_index import DatasetIndex
    from qt_app import dataset_page as module
    from qt_app.theme import apply_theme

    app=QApplication.instance() or QApplication([])
    # Windows' offscreen backend needs an explicitly registered system font
    # for readable captures; this does not install or change application fonts.
    font_path=Path("C:/Windows/Fonts/segoeui.ttf")
    if font_path.is_file(): QFontDatabase.addApplicationFont(str(font_path))
    apply_theme(app,"dark",False)
    library=tmp_path/"library"; library.mkdir()
    image=library/"synthetic.png"
    pixels=QImage(80,80,QImage.Format_RGB32); pixels.fill(QColor("#205072"))
    assert pixels.save(str(image))
    sidecar=image.with_suffix(".tags.json")
    sidecar.write_text('{"schema_version":6}',encoding="utf-8")
    original=(image.read_bytes(),sidecar.read_bytes())
    state=AppState(settings=AppSettings(),knowledge=TagDatabase(tmp_path/"tags.json"))
    profile=state.settings.select_library_root(library)
    dataset=state.dataset
    dataset.configure(state.settings.library_registry(),
        preferred_library_id=profile.stable_id,scope_library_ids=(profile.stable_id,))
    manager=dataset.manager(profile.stable_id)
    manager.root=library; manager.images=[image]
    manager.index=DatasetIndex(library,tmp_path/"index"); manager.index.put(image,["solo"])
    dataset.set_library_availability(profile.stable_id,"current")
    ready=ImageWorkflowState("reviewed","#16a34a","Complete","Ready",100,True)
    assess=Mock(return_value=ready)
    monkeypatch.setattr(module.ImageWorkflowStateService,"assess",assess)
    modal=Mock(); monkeypatch.setattr(module,"show_operation_in_progress",modal)
    page=DatasetPage(state,defer_expensive_initialization=True)
    page.resize(1700,1040); page.show()

    def wait_until(predicate):
        deadline=perf_counter()+5
        while not predicate() and perf_counter()<deadline:
            app.processEvents(); sleep(.01)
        assert predicate()

    def settle_layout():
        until=perf_counter()+.1
        while perf_counter()<until:
            app.processEvents(); sleep(.01)
        page.resize(1700,1040); page.update_responsive_layout(); app.processEvents()

    try:
        assert state.begin_long_operation("library","Opening remembered libraries",exclusive=False)[0]
        library_job=state._operation_gate["library"]
        page.set_dataset(dataset)
        wait_until(lambda:page._deferred_dataset_filter is not None)
        activity_binding=next(
            binding for binding in page._status_footer_bindings
            if page.search_activity_status in binding.widgets
        )
        assert page.result_label.text()=="No image results available yet."
        assert page.search_activity_status.parentWidget() is activity_binding.row
        assert activity_binding.footer.window() is page
        assert "checking" in page.stage_tabs.tabText(2)
        modal.assert_not_called(); assess.assert_not_called()
        page.apply_filters(); page.apply_filters()
        assert page._dataset_search_task is None
        settle_layout()
        wait_capture=tmp_path/"dataset-waiting-1080p.png"
        assert page.grab().save(str(wait_capture))

        state.jobs.release(library_job,state=outcome)
        state.finish_long_operation("library")
        wait_until(lambda:page._dataset_search_results_ready())
        assert page.filtered==(image,)
        assert page.stage_tabs.tabText(2)=="Complete (1)"
        assert page.result_label.text()=="1 matching image(s)"
        assert page._deferred_dataset_filter is None
        assess.assert_called_once_with(image)
        assert (image.read_bytes(),sidecar.read_bytes())==original
        assert not image.with_suffix(".txt").exists()
        assert not page._dataset_filter_retry_timer.isActive()
        if outcome=="complete":
            from tools.test_evidence import build_test_evidence
            from version import VERSION
            settle_layout()
            ready_capture=tmp_path/"dataset-ready-1080p.png"
            assert page.grab().save(str(ready_capture))
            report=tmp_path/"dataset-startup-visual.json"
            report.write_text(json.dumps({
                "evidence":build_test_evidence(Path(__file__).resolve().parents[1],VERSION,Path(__file__)),
                "captures":[str(wait_capture),str(ready_capture)],
                "scope":"Synthetic Dataset waiting and completed filter at 1700 x 1040",
            },indent=2),encoding="utf-8")
            print(f"Dataset startup visual evidence: {report}")
    finally:
        page.request_background_shutdown()
        state.finish_long_operation("library")
        state.jobs.shutdown(wait=True)
        page.pool.waitForDone(5000)
        page.close(); app.processEvents()


def test_caption_handoff_holds_current_filter_but_accepts_explicit_paths(tmp_path,monkeypatch):
    page,_index,_query,_tasks=_async_page(tmp_path,monkeypatch,count=2)
    widget=SimpleNamespace(has_active_background_work=lambda:False,open_scope=Mock())
    page.training_caption_projection=widget
    page.workflow_tabs=SimpleNamespace(currentWidget=lambda:widget,setCurrentWidget=Mock(),show=Mock())
    assert not DatasetPage.open_function(page,"dataset.training_captions.preview",{"scope":"current_filter"})
    widget.open_scope.assert_not_called()
    path=page.dataset.images[0]
    assert DatasetPage.open_function(page,"dataset.training_captions.preview",{"paths":[path]})
    assert widget.open_scope.call_args.args[0]==(path,)


def test_external_import_disables_only_stale_current_filter_scope(tmp_path,monkeypatch):
    from qt_app import dataset_page as module
    page,_index,_query,_tasks=_async_page(tmp_path,monkeypatch,count=2)
    page.selected_paths=lambda:page.dataset.images[:1]
    page.state.knowledge=object()
    captured={}
    control=SimpleNamespace(
        findData=lambda _key:1,currentIndex=lambda:1,setCurrentIndex=Mock(),
        setItemText=Mock(),model=lambda:SimpleNamespace(item=lambda _i:item),
    )
    item=SimpleNamespace(setEnabled=Mock())
    def dialog(*args,**kwargs):
        captured.update(kwargs)
        return SimpleNamespace(scope=control,exec=lambda:module.QDialog.Rejected)
    monkeypatch.setattr(module,"ExternalEvidenceImportDialog",dialog)
    monkeypatch.setattr(module,"OperationJournal",lambda *_:object())
    monkeypatch.setattr(module,"ExternalEvidenceImportCheckpointService",lambda *_args,**_kwargs:object())
    DatasetPage.open_external_evidence_import(page)
    assert captured["filtered"]==()
    assert captured["selected"]==page.dataset.images[:1]
    assert captured["all_paths"]==page.dataset.images
    item.setEnabled.assert_called_once_with(False)
    control.setCurrentIndex.assert_called_once_with(0)
