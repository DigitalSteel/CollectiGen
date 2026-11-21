from pathlib import Path
import time
import pytest
from types import SimpleNamespace
from unittest.mock import Mock,patch

from PySide6.QtWidgets import QApplication

from core import PreparationImageOutcome,PreparationRunResult
from qt_app.dataset_page import DatasetPage
from qt_app.ingest_page import IngestPage
from qt_app.preparation_result_dialog import PreparationResultDialog


def _app():
    return QApplication.instance() or QApplication([])


def test_prepare_result_dialog_bounds_ten_thousand_outcomes(tmp_path):
    app=_app()
    outcomes=[
        PreparationImageOutcome(tmp_path/f"image-{index:05d}.png")
        for index in range(10_000)
    ]
    result=PreparationRunResult(images=len(outcomes),outcomes=outcomes)

    started=time.perf_counter()
    dialog=PreparationResultDialog(result.as_page_result())
    elapsed=time.perf_counter()-started

    assert dialog.result_model.total_count==10_000
    assert dialog.result_model.loaded_count==200
    assert dialog.result_count.text()=="Showing 200 of 10,000 per-image outcome(s)"
    assert not dialog.more_button.isHidden()
    dialog.result_model.fetch_more()
    assert dialog.result_model.loaded_count==400
    assert elapsed<5.0
    dialog.close(); app.processEvents()


def test_prepare_result_dialog_exposes_only_contextual_exact_review_scope(tmp_path):
    app=_app()
    first=tmp_path/"first.png"
    second=tmp_path/"second.png"
    result=PreparationRunResult(
        images=2,
        review_paths=[first,second,first],
        outcomes=[
            PreparationImageOutcome(first,conflicts_held=1,review_required=True),
            PreparationImageOutcome(second,review_required=True),
        ],
    )
    dialog=PreparationResultDialog(result.as_page_result())

    assert dialog.review_paths==(first,second)
    assert not dialog.review_button.isHidden()
    assert dialog.review_button.text()=="Review Remaining Images (2)…"
    assert dialog.review_button.accessibleName()=="Review remaining prepared images"
    dialog._review()
    assert dialog.review_requested
    dialog.close(); app.processEvents()


def test_prepare_result_dialog_hides_review_action_when_nothing_remains(tmp_path):
    app=_app()
    image=tmp_path/"complete.png"
    result=PreparationRunResult(
        images=1,outcomes=[PreparationImageOutcome(image)],
    )
    dialog=PreparationResultDialog(result.as_page_result())

    assert dialog.review_paths==()
    assert dialog.review_button.isHidden()
    dialog.close(); app.processEvents()


def test_ingest_prepare_review_handoff_never_broadens_exact_scope(tmp_path):
    first=tmp_path/"first.png"
    second=tmp_path/"second.png"
    unrelated=tmp_path/"unrelated.png"
    for path in (first,second,unrelated):
        path.write_bytes(b"synthetic")
    harness=SimpleNamespace(
        images=[first,second,unrelated],current_path=None,current_report=None,
        _clear_editor_prefetch=Mock(),_batch_conflict_context={"old":object()},
        _editor_queue=[],_editor_queue_index=0,_preparation_review_scope=set(),
        _reopen_editor_after_inspection=False,select_image=Mock(),
    )
    harness._current_ingest_image=lambda value: IngestPage._current_ingest_image(
        harness,value,
    )

    IngestPage._review_preparation_paths(
        harness,[second,tmp_path/"stale.png",first,second],
    )

    assert harness._editor_queue==[second,first]
    assert harness._preparation_review_scope=={first,second}
    assert unrelated not in harness._editor_queue
    harness.select_image.assert_called_once_with(str(second))


def test_dataset_prepare_review_handoff_checks_exact_available_scope(tmp_path):
    first=tmp_path/"first.png"
    second=tmp_path/"second.png"
    unrelated=tmp_path/"unrelated.png"
    for path in (first,second,unrelated):
        path.write_bytes(b"synthetic")
    harness=SimpleNamespace(
        _batch_conflict_context={"old":object()},_editor_queue=[],
        _editor_queue_index=0,_preparation_review_scope=set(),
        _show_editor_queue=Mock(),dataset=SimpleNamespace(
            images=[first,second,unrelated],
        ),
    )

    with patch.object(DatasetPage,"_storage_scope_ready",return_value=True) as ready:
        DatasetPage._review_preparation_paths(
            harness,[second,tmp_path/"stale.png",first,second],
        )

    assert harness._editor_queue==[second,first]
    assert harness._preparation_review_scope=={first,second}
    assert unrelated not in harness._editor_queue
    ready.assert_called_once_with(
        harness,[second,first],write=True,action="review prepared findings",
    )
    harness._show_editor_queue.assert_called_once_with()


def test_exact_prepare_review_handoffs_remain_linear_at_ten_thousand(tmp_path):
    paths=[tmp_path/f"image-{index:05d}.png" for index in range(10_000)]
    ingest=SimpleNamespace(
        images=list(paths),current_path=None,current_report=None,
        _clear_editor_prefetch=Mock(),_batch_conflict_context={},
        _editor_queue=[],_editor_queue_index=0,_preparation_review_scope=set(),
        _reopen_editor_after_inspection=False,select_image=Mock(),
    )
    dataset=SimpleNamespace(
        dataset=SimpleNamespace(images=list(paths)),
        _batch_conflict_context={},_editor_queue=[],_editor_queue_index=0,
        _preparation_review_scope=set(),_show_editor_queue=Mock(),
    )

    started=time.perf_counter()
    IngestPage._review_preparation_paths(ingest,paths)
    with patch.object(DatasetPage,"_storage_scope_ready",return_value=True):
        DatasetPage._review_preparation_paths(dataset,paths)
    elapsed=time.perf_counter()-started

    assert ingest._editor_queue==paths
    assert dataset._editor_queue==paths
    assert elapsed<2.0


@pytest.mark.parametrize("images,status,cancelled,errors,show", [
    (1,"completed",False,[],False),
    (1,"skipped",False,[],False),
    (1,"partial",False,[],True),
    (1,"conflicted",False,[],True),
    (1,"failed",False,["failure"],True),
    (1,"completed",True,[],True),
    (2,"completed",False,[],True),
])
@pytest.mark.parametrize("from_editor", [False,True])
def test_ingest_prepare_completion_opens_result_and_routes_requested_scope(
    tmp_path,images,status,cancelled,errors,show,from_editor,
):
    review=tmp_path/"review.png"
    review.write_bytes(b"synthetic")
    active_editor=object() if from_editor else None
    page=SimpleNamespace(
        _batch_completion_context="prepare",state=SimpleNamespace(
            finish_long_operation=Mock(),
        ),
        _batch_task=object(),batch_actions=Mock(),refresh_button=Mock(),
        batch_progress=Mock(),cancel_batch_button=Mock(),_state_cache={},
        _shutdown_requested=False,images=[review],render_page=Mock(),
        _start_state_scan=Mock(),current_path=None,
        selected_paths=Mock(return_value=[]),batch_summary=Mock(),
        _finish_preparation_editor=Mock(return_value=active_editor),
        _notify_background_work_finished=Mock(),
        _review_preparation_paths=Mock(),
    )
    result=PreparationRunResult(
        images=images,cancelled=cancelled,errors=errors,review_paths=[review],
        outcomes=[PreparationImageOutcome(review,review_required=True)],
    ).as_page_result()
    result["outcomes"][0]["status"]=status
    dialog=SimpleNamespace(
        exec=Mock(),review_requested=True,review_paths=(review,),
    )

    with patch(
        "qt_app.ingest_page.PreparationResultDialog",return_value=dialog,
    ) as result_dialog, patch("PySide6.QtWidgets.QMessageBox.warning"):
        IngestPage._batch_complete(page,result)

    if show:
        result_dialog.assert_called_once_with(result,parent=active_editor or page)
        dialog.exec.assert_called_once_with()
        page._review_preparation_paths.assert_called_once_with((review,))
    else:
        result_dialog.assert_not_called()
        page._review_preparation_paths.assert_not_called()
    page._finish_preparation_editor.assert_called_once_with()
    page._notify_background_work_finished.assert_called_once_with()


@pytest.mark.parametrize("images,status,cancelled,errors,show", [
    (1,"completed",False,[],False),
    (1,"skipped",False,[],False),
    (1,"partial",False,[],True),
    (1,"conflicted",False,[],True),
    (1,"failed",False,["failure"],True),
    (1,"completed",True,[],True),
    (2,"completed",False,[],True),
])
@pytest.mark.parametrize("from_editor", [False,True])
def test_dataset_prepare_completion_opens_result_and_routes_requested_scope(
    tmp_path,images,status,cancelled,errors,show,from_editor,
):
    review=tmp_path/"review.png"
    review.write_bytes(b"synthetic")
    active_editor=object() if from_editor else None
    page=SimpleNamespace(
        state=SimpleNamespace(finish_long_operation=Mock()),
        _preparation_task=object(),cancel_projection_button=Mock(),
        _refresh_preparation_paths=Mock(),
        _finish_preparation_editor=Mock(return_value=active_editor),
        update_selection_controls=Mock(),_shutdown_requested=False,
        preparation_controls=Mock(),header=Mock(),
        _notify_background_work_finished=Mock(),
        _review_preparation_paths=Mock(),
    )
    result=PreparationRunResult(
        images=images,cancelled=cancelled,errors=errors,review_paths=[review],
        outcomes=[PreparationImageOutcome(review,review_required=True)],
    ).as_page_result()
    result["outcomes"][0]["status"]=status
    dialog=SimpleNamespace(
        exec=Mock(),review_requested=True,review_paths=(review,),
    )

    with patch(
        "qt_app.dataset_page.PreparationResultDialog",return_value=dialog,
    ) as result_dialog, patch("PySide6.QtWidgets.QMessageBox.warning"):
        DatasetPage.preparation_complete(page,result)

    if show:
        result_dialog.assert_called_once_with(result,parent=active_editor or page)
        dialog.exec.assert_called_once_with()
        page._review_preparation_paths.assert_called_once_with((review,))
    else:
        result_dialog.assert_not_called()
        page._review_preparation_paths.assert_not_called()
    page._finish_preparation_editor.assert_called_once_with()
    page._notify_background_work_finished.assert_called_once_with()
