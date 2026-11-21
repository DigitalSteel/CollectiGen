from types import SimpleNamespace
from unittest.mock import Mock


class _Signal:
    def __init__(self):
        self.receiver=None

    def connect(self,receiver):
        self.receiver=receiver


class _Task:
    instances=[]

    def __init__(self,*args,**kwargs):
        self.args=args; self.kwargs=kwargs; self.started=False; self.cancelled=False
        self.signals=SimpleNamespace(
            progress=_Signal(),complete=_Signal(),failed=_Signal(),cancelled=_Signal(),
        )
        self.instances.append(self)

    def start(self):
        self.started=True

    def cancel(self):
        self.cancelled=True


def test_dataset_preparation_starts_behind_named_placeholder(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from qt_app import main_window as module

    app=QApplication.instance() or QApplication([])
    placeholder=module._PageLoadingPlaceholder("Dataset")
    _Task.instances.clear()
    monkeypatch.setattr(module,"CoordinatedCallTask",_Task)
    window=SimpleNamespace(
        state=SimpleNamespace(jobs=object()),_dataset_page_task=None,
        stack=SimpleNamespace(widget=lambda index:placeholder if index==2 else None),
        _dataset_loading_placeholder=lambda:placeholder,
    )

    module.TagManagerWindow._start_dataset_page_preparation(window)

    task=_Task.instances[-1]
    assert task.started
    assert task.kwargs=={"resource":"io","key":"dataset:first-open"}
    assert placeholder.label.text()=="Loading Dataset knowledge…"
    assert placeholder.progress.minimum()==0
    assert placeholder.progress.maximum()==2
    placeholder.close(); app.processEvents()


def test_late_dataset_preparation_completion_is_ignored():
    from qt_app.main_window import TagManagerWindow

    active=object(); late=object()
    window=SimpleNamespace(
        state=object(),_dataset_page_task=active,
        _dataset_page_preparation=None,
    )
    preparation=SimpleNamespace(is_current=Mock(return_value=True))

    TagManagerWindow._dataset_page_preparation_complete(
        window,late,preparation,
    )

    assert window._dataset_page_task is active
    assert window._dataset_page_preparation is None
    preparation.is_current.assert_not_called()


def test_dataset_preparation_invalidation_cancels_and_retries(monkeypatch):
    from qt_app import main_window as module

    task=SimpleNamespace(cancel=Mock())
    restart=Mock()
    window=SimpleNamespace(
        _dataset_page_task=task,_dataset_page_preparation=object(),
        navigation=SimpleNamespace(currentRow=lambda:2),
        _start_dataset_page_preparation=restart,
    )
    monkeypatch.setattr(
        module.QTimer,"singleShot",lambda _delay,callback:callback(),
    )

    module.TagManagerWindow._invalidate_dataset_page_preparation(window)

    task.cancel.assert_called_once_with()
    assert window._dataset_page_task is None
    assert window._dataset_page_preparation is None
    restart.assert_called_once_with()


def test_cached_dataset_preparation_invalidation_retries(monkeypatch):
    from qt_app import main_window as module

    restart=Mock()
    window=SimpleNamespace(
        _dataset_page_task=None,_dataset_page_preparation=object(),
        _dataset_preparation_shutdown=False,
        _pending_dataset_page_actions=[Mock()],
        navigation=SimpleNamespace(currentRow=lambda:0),
        _start_dataset_page_preparation=restart,
    )
    monkeypatch.setattr(
        module.QTimer,"singleShot",lambda _delay,callback:callback(),
    )

    module.TagManagerWindow._invalidate_dataset_page_preparation(window)

    assert window._dataset_page_preparation is None
    restart.assert_called_once_with()


def test_materialization_rechecks_freshness_before_opening_dataset(monkeypatch):
    from qt_app import main_window as module
    from qt_app.main_window import TagManagerWindow

    preparation=SimpleNamespace(is_current=Mock(return_value=True))
    dataset_page=SimpleNamespace(resume_visible_background_work=Mock())
    action=Mock()
    window=SimpleNamespace(
        state=object(),_dataset_page_preparation=preparation,
        _dataset_preparation_shutdown=False,
        _pending_dataset_page_actions=[action],
        navigation=SimpleNamespace(currentRow=lambda:2),
        stack=SimpleNamespace(setCurrentIndex=Mock()),
    )
    def ensure(index):
        assert index==2
        window.dataset_page=dataset_page
    window._ensure_page=Mock(side_effect=ensure)
    monkeypatch.setattr(
        module.QTimer,"singleShot",lambda _delay,callback:callback(),
    )

    TagManagerWindow._materialize_prepared_dataset_page(window)

    preparation.is_current.assert_called_once_with(window.state)
    window._ensure_page.assert_called_once_with(2)
    window.stack.setCurrentIndex.assert_called_once_with(2)
    dataset_page.resume_visible_background_work.assert_called_once_with()
    action.assert_called_once_with()
    assert window._pending_dataset_page_actions==[]


def test_ensure_page_materializes_dataset_once_with_preparation(monkeypatch):
    from qt_app import main_window as module

    class Page:
        def __init__(self):
            for name in (
                "refresh_requested","change_library","content_ratings_requested",
                "edit_tag_requested","create_tag_requested","knowledge_changed",
                "open_tag_encyclopedia","downstream_updates_changed",
                "open_automation","ingest_source_correction_return_requested",
                "refresh_external_evidence","library_paths_changed",
            ):
                setattr(self,name,_Signal())
            self.set_dataset=Mock()

    page=Page(); factory=Mock(return_value=page)
    monkeypatch.setattr(module,"DatasetPage",factory)
    preparation=SimpleNamespace(is_current=Mock(return_value=True))
    placeholder=SimpleNamespace(deleteLater=Mock())
    stack=SimpleNamespace(
        widget=Mock(return_value=placeholder),removeWidget=Mock(),insertWidget=Mock(),
        currentWidget=Mock(return_value=placeholder),setCurrentWidget=Mock(),
    )
    monkeypatch.setattr(module,"QSignalBlocker",lambda _stack:object())
    callbacks={name:Mock() for name in (
        "refresh_library","refresh_moved_images","choose_library","request_content_safety",
        "edit_system_tag","create_system_tag","open_tag_encyclopedia_review",
        "_refresh_downstream_update_notice","open_automation_function",
        "_return_ingest_source_correction","force_refresh_external_metadata",
    )}
    window=SimpleNamespace(
        state=SimpleNamespace(dataset=object()),qt_settings=object(),stack=stack,
        _defer_expensive_page_initialization=True,
        _dataset_page_preparation=preparation,**callbacks,
    )
    window.knowledge_data_changed=Mock()

    module.TagManagerWindow._ensure_page(window,2)

    factory.assert_called_once_with(
        window.state,defer_expensive_initialization=True,
        ui_settings=window.qt_settings,preparation=preparation,
    )
    assert window.dataset_page is page
    assert window._dataset_page_preparation is None
    page.set_dataset.assert_called_once_with(window.state.dataset)
    stack.removeWidget.assert_called_once_with(placeholder)
    stack.insertWidget.assert_called_once_with(2,page)
    stack.setCurrentWidget.assert_called_once_with(page)


def test_ingest_correction_scope_is_consumed_only_after_dataset_is_ready(tmp_path):
    from qt_app.main_window import TagManagerWindow

    image=tmp_path/"incoming.png"
    ingest=SimpleNamespace(
        consume_source_correction_handoff=Mock(return_value=image),
        source_correction_image_is_current=Mock(return_value=True),
    )
    navigation=SimpleNamespace(
        setCurrentRow=Mock(),currentRow=lambda:2,
    )
    window=SimpleNamespace(
        ingest_page=ingest,navigation=navigation,
        _pending_dataset_page_actions=[],_ensure_page=Mock(),
    )
    scope={"image":str(image),"origin":"synthetic"}

    assert TagManagerWindow.open_ingest_source_correction(window,scope)
    ingest.consume_source_correction_handoff.assert_not_called()
    assert len(window._pending_dataset_page_actions)==1

    dataset=SimpleNamespace(
        open_ingest_source_correction=Mock(return_value=True),
        has_contextual_projection_handoff=Mock(return_value=True),
    )
    window.dataset_page=dataset
    assert window._pending_dataset_page_actions.pop()()
    ingest.consume_source_correction_handoff.assert_called_once_with(scope)
    dataset.open_ingest_source_correction.assert_called_once()


def test_deferred_dataset_function_freezes_scope_snapshot():
    from qt_app.main_window import TagManagerWindow

    navigation=SimpleNamespace(setCurrentRow=Mock())
    window=SimpleNamespace(
        navigation=navigation,_pending_dataset_page_actions=[],
        _ensure_page=Mock(),
    )
    scope={"stable_ids":["tag-blue"]}

    assert TagManagerWindow.open_dataset_function(
        window,"dataset.training_captions.preview",scope,
    )
    scope["stable_ids"].append("tag-red")
    page=SimpleNamespace(open_function=Mock(return_value=True))
    window.dataset_page=page
    assert window._pending_dataset_page_actions.pop()()

    page.open_function.assert_called_once_with(
        "dataset.training_captions.preview",{"stable_ids":["tag-blue"]},
    )


def test_shutdown_blocks_action_already_scheduled_after_materialization(monkeypatch):
    from qt_app import main_window as module

    callbacks=[]; action=Mock()
    monkeypatch.setattr(
        module.QTimer,"singleShot",
        lambda _delay,callback:callbacks.append(callback),
    )
    preparation=SimpleNamespace(is_current=Mock(return_value=True))
    window=SimpleNamespace(
        state=object(),_dataset_preparation_shutdown=False,
        _dataset_page_preparation=preparation,
        _pending_dataset_page_actions=[action],
        navigation=SimpleNamespace(currentRow=lambda:0),
        stack=SimpleNamespace(setCurrentIndex=Mock()),
    )
    def ensure(_index):
        window.dataset_page=SimpleNamespace()
    window._ensure_page=ensure

    module.TagManagerWindow._materialize_prepared_dataset_page(window)
    assert len(callbacks)==1
    window._dataset_preparation_shutdown=True
    callbacks.pop()()

    action.assert_not_called()


def test_deferred_batch_ai_freezes_paths_and_rechecks_write_readiness(monkeypatch,tmp_path):
    from qt_app import main_window as module

    first=tmp_path/"first.png"; later=tmp_path/"later.png"
    dataset=SimpleNamespace(
        manager_for_path=Mock(return_value=object()),
        storage_availability=Mock(
            return_value=SimpleNamespace(ready_for_write=False),
        ),
    )
    window=SimpleNamespace(
        state=SimpleNamespace(dataset=dataset),
        navigation=SimpleNamespace(setCurrentRow=Mock()),
        _pending_dataset_page_actions=[],_ensure_page=Mock(),
    )
    information=Mock()
    monkeypatch.setattr(module.QMessageBox,"information",information)
    requested=[first]

    assert module.TagManagerWindow.force_ai_from_anywhere(
        window,requested,"captions",
    )
    requested.append(later)
    window.dataset_page=SimpleNamespace(run_batch_ai=Mock())
    assert window._pending_dataset_page_actions.pop()() is False

    dataset.storage_availability.assert_called_once_with(first)
    window.dataset_page.run_batch_ai.assert_not_called()
    information.assert_called_once()
