from pathlib import Path
from time import monotonic,sleep
from types import SimpleNamespace
from unittest.mock import Mock


class _HoldingPool:
    def __init__(self):
        self.task=None

    def start(self,task):
        self.task=task


def _button():
    return SimpleNamespace(
        setEnabled=Mock(),setText=Mock(),show=Mock(),hide=Mock(),
    )


def _page(path):
    state=SimpleNamespace(
        knowledge=object(),
        begin_long_operation=Mock(return_value=(True,None)),
        update_long_operation=Mock(),finish_long_operation=Mock(),
    )
    pool=_HoldingPool()
    page=SimpleNamespace(
        _batch_task=None,batch_mode="verify",
        batch_search=SimpleNamespace(target="synthetic tag"),
        batch_selected={str(path)},batch_undo=[(path,object())],
        state=state,characters=object(),dataset=SimpleNamespace(index=None),
        pool=pool,header=SimpleNamespace(set_status=Mock()),
        apply_batch_button=_button(),undo_batch_button=_button(),
        cancel_projection_button=_button(),
        _visible_batch_paths=Mock(return_value=[path]),
        _exception_storage_ready=Mock(return_value=True),
        update_selection_controls=Mock(),
        _batch_apply_complete=Mock(),_batch_undo_complete=Mock(),
        _batch_task_cancelled=Mock(),_batch_task_failed=Mock(),
    )
    return page,pool


def test_dataset_batch_apply_returns_before_image_io(monkeypatch):
    from qt_app import dataset_page as module

    path=Path("synthetic-library")/"slow.png"
    page,pool=_page(path); opened=[]

    class SlowRecord:
        def __init__(self,_path):
            opened.append(_path); sleep(0.30)

    monkeypatch.setattr(module,"ImageRecord",SlowRecord)
    monkeypatch.setattr(module,"capture_operation",lambda *a,**k:None)
    monkeypatch.setattr(
        module.QMessageBox,"question",lambda *_args:module.QMessageBox.Yes,
    )

    started=monotonic()
    module.DatasetPage.apply_batch_page(page)
    elapsed=monotonic()-started

    assert elapsed<0.10
    assert opened==[]
    assert pool.task is page._batch_task
    assert "Applying Dataset review decisions" in page.header.set_status.call_args.args[0]
    page.cancel_projection_button.show.assert_called_once_with()


def test_dataset_batch_review_returns_before_image_io_and_keeps_exact_scope(monkeypatch):
    from qt_app import dataset_page as module

    path=Path("synthetic-library")/"slow.png"
    page,pool=_page(path); opened=[]
    target=((path,),"saved-batch-operation")
    snapshots=list(page.batch_undo)
    page._batch_history_target=target
    page._review_history_target=lambda kind:module.DatasetPage._review_history_target(page,kind)
    page.open_saved_history=Mock()
    page.batch_selected={str(Path("synthetic-library")/"different.png")}

    class SlowRecord:
        def __init__(self,_path):
            opened.append(_path); sleep(0.30)

    monkeypatch.setattr(module,"ImageRecord",SlowRecord)

    started=monotonic()
    module.DatasetPage.undo_batch(page)
    elapsed=monotonic()-started

    assert elapsed<0.10
    assert opened==[]
    assert pool.task is None and page._batch_task is None
    page.open_saved_history.assert_called_once_with(paths=target[0],operation_id=target[1])
    assert page.batch_undo==snapshots
    page.cancel_projection_button.show.assert_not_called()


def test_dataset_card_file_actions_keep_exact_card_scope():
    from qt_app.dataset_page import DatasetPage

    first=Path("synthetic-library")/"first.png"
    second=Path("synthetic-library")/"second.png"
    page=SimpleNamespace(
        _reorganize_paths=Mock(),move_selected_to_library=Mock(),
        sync_selected_data=Mock(),_export_training_captions=Mock(),
        add_selected_to_concept=Mock(),
        _begin_organization_transfer_preview=Mock(),
    )

    DatasetPage._gallery_file_action(page,(first,second),"library")
    page.move_selected_to_library.assert_called_once_with(paths=[first,second])

    DatasetPage._gallery_file_action(page,(first,second),"backup_metadata")
    page.sync_selected_data.assert_called_once_with(
        [first,second],preferred_targets=("metadata",),
    )

    DatasetPage._gallery_file_action(page,(first,second),"export_training")
    page._export_training_captions.assert_called_once_with([first,second])

    DatasetPage._gallery_file_action(page,(first,second),"add_to_collection")
    page.add_selected_to_concept.assert_called_once_with(paths=(first,second))


def test_collection_add_preserves_context_paths(monkeypatch):
    from qt_app import dataset_page as module
    page=SimpleNamespace(selected_paths=lambda:(Path("selected.png"),))
    clicked=Path("other-clicked.png")
    monkeypatch.setattr(module.DatasetPage,"_dataset_search_results_ready",lambda _page:True)
    opened=Mock()
    monkeypatch.setattr(module.DatasetPage,"open_concept_groups",opened)
    module.DatasetPage.add_selected_to_concept(page,paths=(clicked,))
    opened.assert_called_once_with(page,include_selection=True,selected_paths=(clicked,))


def test_collection_dialog_guards_original_selection_even_for_unselected_clicked_image(monkeypatch,tmp_path):
    from qt_app import dataset_page as module
    from qt_app import concept_group_dialog
    selected=[Path("selected.png")]; clicked=Path("clicked.png")
    page=SimpleNamespace(selected_paths=lambda:tuple(selected),dataset=object(),settings=Mock(),
        _dataset_scope_generation=1,state=SimpleNamespace(jobs=object(),
            history_configuration=SimpleNamespace(settings_path=tmp_path/"settings.json")),
        plan_concept_training=Mock(),_preview_collection_image=Mock(),_notify_background_work_finished=Mock())
    dialog=Mock(); factory=Mock(return_value=dialog)
    monkeypatch.setattr(concept_group_dialog,"ConceptGroupDialog",factory)
    monkeypatch.setattr(module.DatasetPage,"_storage_scope_ready",lambda *_args,**_kwargs:True)
    module.DatasetPage.open_concept_groups(page,include_selection=True,selected_paths=(clicked,))
    kwargs=factory.call_args.kwargs
    assert kwargs["selected_paths"]==(clicked,) and kwargs["scope_current"]()
    selected.append(Path("second.png"))
    assert not kwargs["scope_current"]()
    assert kwargs["dataset_current"]()
    selected.pop(); page._dataset_scope_generation+=1
    assert not kwargs["scope_current"]()
    assert not kwargs["dataset_current"]()


def test_collection_image_preview_uses_shared_protected_view_and_readability_guard(monkeypatch):
    from qt_app import dataset_page as module
    from qt_app import gallery
    from core.federated_dataset import LibraryImageIdentity
    identity=LibraryImageIdentity("library.a","image.png"); path=Path("synthetic/image.png")
    page=SimpleNamespace(dataset=SimpleNamespace(path_for_identity=lambda _identity:path,identity_for_path=lambda _path:identity))
    card=Mock(); factory=Mock(return_value=card)
    monkeypatch.setattr(gallery,"ImageCard",factory)
    monkeypatch.setattr(module.DatasetPage,"_storage_scope_ready",lambda *_args,**_kwargs:True)
    module.DatasetPage._preview_collection_image(page,{"library_id":"library.a","relative_path":"image.png"})
    factory.assert_called_once_with(path,page)
    card.show_large_preview.assert_called_once_with(); card.deleteLater.assert_called_once_with()
    monkeypatch.setattr(module.DatasetPage,"_storage_scope_ready",lambda *_args,**_kwargs:False)
    module.DatasetPage._preview_collection_image(page,{"library_id":"library.a","relative_path":"image.png"})
    assert factory.call_count==1


def test_dataset_card_file_actions_refuse_busy_operation(monkeypatch):
    from qt_app import dataset_page as module

    page=SimpleNamespace(
        batch_mode=False,_projection_task=None,_library_move_task=object(),
        _preparation_task=None,_batch_task=None,_organization_transfer_task=None,
        _training_export_task=None,_training_candidate_task=None,
        _metadata_backup_task=None,_reorganize_paths=Mock(),
        move_selected_to_library=Mock(),sync_selected_data=Mock(),
        _export_training_captions=Mock(),_begin_organization_transfer_preview=Mock(),
    )
    blocked=Mock()
    monkeypatch.setattr(module,"show_operation_in_progress",blocked)

    module.DatasetPage._gallery_file_action(
        page,(Path("synthetic-library")/"first.png",),"library",
    )

    blocked.assert_called_once_with(page,"Dataset task")
    page.move_selected_to_library.assert_not_called()
